"""Generate unsigned Shortcuts plists for iPhone, ready for 'shortcuts sign'.

Build with --output DIR. An optional --origin https://host fixes the upload
destination. Otherwise Sync asks for the complete HTTPS URL during setup.
Neither mode reads a token or a Wi-Fi name from the build environment.

The parameter shapes follow the Shortcuts action metadata documented at
https://studio.shortcuty.app/docs/actions and the folder import pattern in
https://gist.github.com/extratone/f0debc4ccc32ee1349be4e8632c2367b .
"""
import argparse
from contextlib import contextmanager
from pathlib import Path
import plistlib
import re
from uuid import NAMESPACE_URL, uuid5


SYNC = "Handover Sync"
VOICE = "Handover Voice"
DATE_FORMAT = "yyyyMMdd-HHmmss-SSS-Z"
LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
HOST = rf"{LABEL}(?:\.{LABEL})*"
# Shortcuts Match Text uses ICU. Its \z anchor excludes a trailing newline.
ENDPOINT = rf"\Ahttps://{HOST}/api/voice\z"
TOKEN = r"\A[A-Za-z0-9._~+/-]{16,512}={0,2}\z"
# Match only the basename. A path can include the extension even when Files
# hides it in the display name. Never include a parent directory in the header.
RECORDING = (
    r"(?:\A|(?<=/))Handover-[0-9]{8}-[0-9]{6}-[0-9]{3}-[+-][0-9]{4}\.m4a\z"
)
SAVED = r"\Asaved\z"
WIFI_QUESTION = "Enter your home Wi-Fi name exactly as it appears in Settings."
FOLDER_QUESTION = ("Choose the Handover folder under On My iPhone. "
                   "Use the same dedicated folder for both shortcuts.")


def attachment(**value):
    return {"WFSerializationType": "WFTextTokenAttachment", "Value": value}


def text(value, prefix="", suffix=""):
    """Build a text field with an optional, explicitly wired magic variable."""
    if isinstance(value, str):
        payload = {"string": value}
    else:
        offset = len(prefix.encode("utf-16-le")) // 2
        payload = {"string": prefix + "\ufffc" + suffix,
                   "attachmentsByRange": {f"{{{offset}, 1}}": value["Value"]}}
    return {"WFSerializationType": "WFTextTokenString", "Value": payload}


def dictionary(**fields):
    rows = [{"WFItemType": 0, "WFKey": text(k), "WFValue": v}
            for k, v in fields.items()]
    return {"WFSerializationType": "WFDictionaryFieldValue",
            "Value": {"WFDictionaryFieldValueItems": rows}}


class Workflow:
    """Keep setup indices, action references and control-flow pairs in sync."""

    def __init__(self, name, glyph, color):
        self.name = name
        self.actions = []
        self.questions = []
        self.icon = {"WFWorkflowIconGlyphNumber": glyph, "WFWorkflowIconStartColor": color}

    def identifier(self, kind):
        # Reproducible plists make reviews independent of the signing step.
        key = f"{self.name}/{len(self.actions)}/{kind}"
        return str(uuid5(NAMESPACE_URL, key)).upper()

    def action(self, kind, output=None, **params):
        if output is not None:
            params["UUID"] = self.identifier(kind)
        self.actions.append({"WFWorkflowActionIdentifier": "is.workflow.actions." + kind,
                             "WFWorkflowActionParameters": params})
        if output is not None:
            return attachment(Type="ActionOutput", OutputUUID=params["UUID"], OutputName=output)

    def question(self, field, prompt):
        self.questions.append({"ActionIndex": len(self.actions), "Category": "Parameter",
                               "ParameterKey": field, "Text": prompt})

    def setting(self, label, prompt):
        self.question("WFTextActionText", prompt)
        return self.action("gettext", label, WFTextActionText="", CustomOutputName=label)

    def folder(self):
        # Current Shortcuts uses File/WFFile for both files and folders.
        # Bind a device-local folder at import without a cloud default.
        self.question("WFFile", FOLDER_QUESTION)
        return self.action("file", "Folder")

    def match(self, value, pattern):
        return self.action("text.match", "Matches", text=text(value), ShowWhenRun=False,
                           WFMatchTextPattern=pattern, WFMatchTextCaseSensitive=True)

    @contextmanager
    def block(self, kind, **params):
        group = self.identifier("group")
        self.action(kind, GroupingIdentifier=group, WFControlFlowMode=0, **params)
        yield
        self.action(kind, GroupingIdentifier=group, WFControlFlowMode=2, UUID=self.identifier(kind))

    def when(self, value, equals=None, *, missing=False):
        # 100/101 are "has any value"/"has no value", and 4 is "is".
        params = ({"WFCondition": 101 if missing else 100} if equals is None else
                  {"WFCondition": 4, "WFConditionalActionString": text(equals)})
        return self.block("conditional", WFInput={"Type": "Variable", "Variable": value},
                          **params)

    @contextmanager
    def at_home(self, home):
        network = self.action("getwifi", "Network Details", WFNetworkDetailsNetwork="Wi-Fi",
                              WFWiFiDetail="Network Name")
        # Never consider a missing SSID to be a match for an empty answer.
        with self.when(network), self.when(network, equals=home):
            yield

    def plist(self):
        return {"WFWorkflowName": self.name, "WFWorkflowIcon": self.icon,
                "WFWorkflowActions": self.actions, "WFWorkflowImportQuestions": self.questions,
                "WFQuickActionSurfaces": [], "WFWorkflowTypes": [],
                "WFWorkflowInputContentItemClasses": [], "WFWorkflowOutputContentItemClasses": [],
                "WFWorkflowHasOutputFallback": False, "WFWorkflowHasShortcutInputVariables": False,
                "WFWorkflowClientVersion": "4407", "WFWorkflowMinimumClientVersion": 1106,
                "WFWorkflowMinimumClientVersionString": "1106"}


def voice():
    w = Workflow(VOICE, glyph=59780, color=0xFD6631FF)
    folder = w.folder()
    start = w.action("date", "Date", WFDateActionMode="Current Date")
    audio = w.action("recordaudio", "Recorded Audio", WFRecordingCompression="Normal",
                     WFRecordingStart="Immediately", WFRecordingEnd="On Tap")
    stamp = w.action("format.date", "Formatted Date", WFDate=text(start),
                     WFDateFormatStyle="Custom", WFDateFormat=DATE_FORMAT)
    named = w.action("setitemname", "Renamed Item", WFInput=audio,
                     WFName=text(stamp, "Handover-", ".m4a"))
    saved = w.action("documentpicker.save", "Saved File", WFInput=named, WFFolder=folder,
                     WFAskWhereToSave=False, WFSaveFileOverwrite=False)
    with w.when(saved):
        # Clear implicit input so the notification cannot attach the audio.
        w.action("nothing")
        w.action("notification", WFNotificationActionTitle="Handover",
                 WFNotificationActionBody="Voice note saved on iPhone",
                 WFNotificationActionSound=False)

        # A missing network, a failed upload or an unavailable second shortcut
        # cannot prevent the recording from reaching the local folder.
        home = w.setting("Home Wi-Fi", WIFI_QUESTION)
        with w.at_home(home):
            w.action("nothing")
            w.action("runworkflow", WFWorkflowName=SYNC,
                     WFWorkflow={"workflowName": SYNC, "isSelf": False})
    w.action("nothing")
    return w.plist()


def upload(w, item, filename, token, endpoint):
    headers = dictionary(**{
        "Authorization": text(token, "Bearer "),
        "X-Handover-Recording": text(filename),
        "Content-Type": text("application/octet-stream"),
    })
    # Keep the File body wired directly to an action output. Interpolating it
    # into a text field can send the file's display name instead of its bytes.
    reply = w.action("downloadurl", "Contents of URL", WFURL=text(endpoint),
                     WFHTTPMethod="POST", WFHTTPBodyType="File", WFRequestVariable=item,
                     WFHTTPHeaders=headers, WFFormValues=dictionary(), ShowHeaders=True)
    response = w.action("detect.text", "Text", WFInput=reply)
    accepted = w.match(response, SAVED)
    with w.when(accepted):
        # Keep the original file reference, never a path or the server reply.
        w.action("appendvariable", WFVariableName="ConfirmedFiles", WFInput=item)
    with w.when(accepted, missing=True):
        w.action("nothing")
        w.action("notification", WFNotificationActionTitle="Handover Sync",
                 WFNotificationActionBody="A recording was not confirmed. It is still in your Handover folder.",
                 WFNotificationActionSound=False)


def archive_confirmed(w, folder):
    # Finish all uploads before changing any files. An iOS file-provider
    # failure during cleanup must never prevent later clips from reaching sync.
    confirmed = attachment(Type="Variable", VariableName="ConfirmedFiles")
    with w.when(confirmed):
        sent = w.action("file.createfolder", "Folder", WFFolder=folder,
                        WFFilePath=text("Sent"))
        with w.when(sent), w.block("repeat.each", WFInput=confirmed):
            w.action("file.move", WFFile=attachment(Type="Variable", VariableName="Repeat Item"),
                     WFFolder=sent, WFReplaceExisting=False)
            w.action("nothing")


def sync(origin=None):
    if origin is not None and not re.fullmatch(rf"https://{HOST}/?", origin):
        raise ValueError("Supply an HTTPS hostname without credentials, port, path or query.")

    w = Workflow(SYNC, glyph=59846, color=0x1B9AF7FF)
    home = w.setting("Home Wi-Fi", WIFI_QUESTION)
    token = w.setting("Upload token", "Paste just the Handover voice upload token, without Bearer.")
    folder = w.folder()
    if origin is None:
        endpoint = w.setting("Upload URL", "Paste the complete HTTPS address ending in /api/voice.")
    else:
        endpoint = origin.rstrip("/") + "/api/voice"

    valid_token = w.match(token, TOKEN)
    valid_url = w.match(endpoint, ENDPOINT)
    with w.when(valid_token), w.when(valid_url):
        w.action("nothing")
        w.action("setvariable", WFVariableName="ConfirmedFiles")
        files = w.action("file.getfoldercontents", "Contents of Folder", WFFolder=folder,
                         Recursive=False)
        with w.block("repeat.each", WFInput=files):
            # One file per iteration. Keep the same typed reference for both
            # upload and archival even when a nested action changes its input.
            item = w.action("getitemfromlist", "Item from List", WFItemSpecifier="First Item",
                            WFInput=attachment(Type="Variable", VariableName="Repeat Item"))
            path = w.action("properties.files", "File Path", WFInput=item,
                            WFContentItemPropertyName="File Path")
            filename = w.match(path, RECORDING)
            with w.when(filename), w.at_home(home):
                upload(w, item, filename, token, endpoint)
            # Do not let Repeat Results implicitly collect audio or a reply.
            w.action("nothing")
        archive_confirmed(w, folder)
    w.action("nothing")
    return w.plist()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build unsigned Handover iPhone shortcuts.")
    parser.add_argument("--origin", help="Fix the HTTPS site instead of asking for a URL on import.")
    parser.add_argument("--output", type=Path, required=True, help="Directory for unsigned files.")
    args = parser.parse_args(argv)
    try:
        workflows = [sync(args.origin), voice()]
    except ValueError as exc:
        parser.error(str(exc))
    args.output.mkdir(parents=True, exist_ok=True)
    for workflow in workflows:
        path = args.output / (workflow["WFWorkflowName"] + ".shortcut")
        path.write_bytes(plistlib.dumps(workflow, fmt=plistlib.FMT_BINARY, sort_keys=False))
        print(path)


if __name__ == "__main__":
    main()
