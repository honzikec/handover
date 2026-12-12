"""Check the generated workflow graph without running or reading user shortcuts."""
import contextlib
import io
from pathlib import Path
import plistlib
import re
import tempfile
import unittest

from ios import shortcuts


def actions(workflow):
    return [(a["WFWorkflowActionIdentifier"].split("actions.", 1)[1],
             a["WFWorkflowActionParameters"]) for a in workflow["WFWorkflowActions"]]


def source(field):
    """Follow a single Shortcuts magic variable to its producing action."""
    value = field["Value"]
    if field["WFSerializationType"] == "WFTextTokenString":
        index = value["string"].index("\ufffc")
        value = value["attachmentsByRange"][f"{{{index}, 1}}"]
    return value["VariableName"] if value["Type"] == "Variable" else value["OutputUUID"]


def guards(workflow, target):
    """Find all If blocks that enclose this operation."""
    conditions = []
    for kind, params in actions(workflow):
        if kind == target:
            return {source(c["WFInput"]["Variable"]): c for c in conditions}
        if kind == "conditional":
            if params["WFControlFlowMode"] == 0:
                conditions.append(params)
            else:
                conditions.pop()
    raise AssertionError(f"No {target} action")


def matches(pattern, value):
    # Python before 3.14 spells ICU's absolute end anchor \Z.
    return re.search(pattern.replace(r"\z", r"\Z"), value)


class ShortcutTests(unittest.TestCase):
    def test_generic_binary_files_and_setup_bindings(self):
        with tempfile.TemporaryDirectory() as output, contextlib.redirect_stdout(io.StringIO()):
            shortcuts.main(["--output", output])
            names = ("Handover Voice", "Handover Sync")
            self.assertEqual(sorted(p.stem for p in Path(output).glob("*.shortcut")), sorted(names))
            for name in names:
                data = (Path(output) / (name + ".shortcut")).read_bytes()
                self.assertTrue(data.startswith(b"bplist00"))
                workflow = plistlib.loads(data)
                self.assertEqual(workflow["WFWorkflowName"], name)
                self.assertNotIn("icloud", str(workflow).lower())
                self.assertNotIn("https://handover.", str(workflow))
                prompts = workflow["WFWorkflowImportQuestions"]
                self.assertEqual(len(prompts), 2 if name == "Handover Voice" else 4)
                for q in prompts:
                    self.assertNotIn("DefaultValue", q)
                    kind, params = actions(workflow)[q["ActionIndex"]]
                    if q["ParameterKey"] == "WFFile":
                        self.assertEqual(kind, "file")
                        self.assertNotIn("WFFile", params)
                        self.assertIn("On My iPhone", q["Text"])
                    else:
                        self.assertEqual(kind, "gettext")
                        self.assertEqual(params[q["ParameterKey"]], "")

    def test_bound_and_generic_urls_reject_unsafe_destinations(self):
        origin = "https://handover.example"
        workflow = shortcuts.sync(origin + "/")
        self.assertEqual(len(workflow["WFWorkflowImportQuestions"]), 3)
        url = dict(actions(workflow))["downloadurl"]["WFURL"]["Value"]["string"]
        self.assertEqual(url, origin + "/api/voice")
        self.assertTrue(matches(shortcuts.ENDPOINT, url))
        for bad in ["http://host", "https://a@b", "https://user:pass@host", "https://a?b",
                    "https://a#b", "https://a/other", "https://a:444", "https://a\r\nb", ""]:
            with self.assertRaises(ValueError):
                shortcuts.sync(bad)
            self.assertIsNone(matches(shortcuts.ENDPOINT, bad + "/api/voice"))
        self.assertFalse(matches(shortcuts.ENDPOINT, url + "\n"))
        self.assertTrue(matches(shortcuts.TOKEN, "a" * 32))
        self.assertFalse(matches(shortcuts.TOKEN, "a" * 32 + "\r\nheader"))

    def test_group_pairs_and_magic_variable_order(self):
        def references(obj):
            if isinstance(obj, dict):
                if "OutputUUID" in obj:
                    yield obj["OutputUUID"]
                for value in obj.values():
                    yield from references(value)
            elif isinstance(obj, list):
                for value in obj:
                    yield from references(value)

        for workflow in [shortcuts.voice(), shortcuts.sync(), shortcuts.sync("https://local.test")]:
            stack, seen = [], set()
            for kind, p in actions(workflow):
                self.assertTrue(set(references(p)) <= seen)
                if "UUID" in p:
                    self.assertNotIn(p["UUID"], seen)
                    seen.add(p["UUID"])
                if "GroupingIdentifier" in p:
                    ident = (kind, p["GroupingIdentifier"])
                    if p["WFControlFlowMode"] == 0:
                        stack.append(ident)
                    else:
                        self.assertEqual(p["WFControlFlowMode"], 2)
                        self.assertEqual(stack.pop(), ident)
            self.assertEqual(stack, [])

    def assert_home_only(self, workflow, operation):
        items = dict(actions(workflow))
        wifi = items["getwifi"]
        self.assertEqual(wifi["WFWiFiDetail"], "Network Name")
        check = guards(workflow, operation)[wifi["UUID"]]
        self.assertEqual(check["WFCondition"], 4)
        ssid = next(p for kind, p in actions(workflow) if p.get("CustomOutputName") == "Home Wi-Fi")
        self.assertEqual(source(check["WFConditionalActionString"]), ssid["UUID"])

    def test_capture_is_local_first(self):
        voice = shortcuts.voice()
        seq = [kind for kind, _ in actions(voice)]
        self.assertNotIn("downloadurl", seq)
        self.assertNotIn("file.delete", seq)
        self.assertLess(seq.index("documentpicker.save"), seq.index("notification"))
        self.assertLess(seq.index("notification"), seq.index("getwifi"))
        p = dict(actions(voice))
        self.assertEqual(p["recordaudio"]["WFRecordingStart"], "Immediately")
        self.assertEqual(p["recordaudio"]["WFRecordingEnd"], "On Tap")
        self.assertEqual(p["recordaudio"]["WFRecordingCompression"], "Normal")
        self.assertEqual(p["format.date"]["WFDateFormat"], "yyyyMMdd-HHmmss-SSS-Z")
        self.assertEqual(source(p["format.date"]["WFDate"]), p["date"]["UUID"])
        self.assertEqual(source(p["setitemname"]["WFInput"]), p["recordaudio"]["UUID"])
        file_name = p["setitemname"]["WFName"]
        self.assertEqual(source(file_name), p["format.date"]["UUID"])
        self.assertEqual(file_name["Value"]["string"], "Handover-\ufffc.m4a")
        saved = p["documentpicker.save"]
        self.assertEqual(source(saved["WFInput"]), p["setitemname"]["UUID"])
        self.assertEqual(source(saved["WFFolder"]), p["file"]["UUID"])
        self.assertFalse(saved["WFSaveFileOverwrite"] or saved["WFAskWhereToSave"])
        self.assertFalse(p["notification"]["WFNotificationActionSound"])
        self.assertIn(saved["UUID"], guards(voice, "notification"))
        self.assertIn(saved["UUID"], guards(voice, "runworkflow"))
        self.assertEqual(p["runworkflow"]["WFWorkflow"]["workflowName"], "Handover Sync")
        self.assert_home_only(voice, "runworkflow")

    def test_only_exact_recording_basenames(self):
        name = "Handover-20261212-081501-765-+0100.m4a"
        for prefix in ["", "/On My iPhone/Handover/", "/private/Files/A B/"]:
            self.assertEqual(matches(shortcuts.RECORDING, prefix + name).group(), name)
        self.assertTrue(matches(shortcuts.RECORDING, name.replace("+0100", "-0330")))
        for other in ["voice.m4a", "project-" + name, name + ".m4a", name + ".bak",
                      name + "\n", name + "/other.m4a", name[:-4], name.upper()]:
            self.assertFalse(matches(shortcuts.RECORDING, other))

    def test_raw_upload_and_acknowledgement_before_archiving(self):
        workflow = shortcuts.sync()
        self.assert_home_only(workflow, "downloadurl")
        p = dict(actions(workflow))
        listing = p["file.getfoldercontents"]
        self.assertFalse(listing["Recursive"])
        self.assertEqual(source(listing["WFFolder"]), p["file"]["UUID"])
        self.assertEqual(p["getitemfromlist"]["WFInput"]["Value"]["VariableName"], "Repeat Item")
        request = p["downloadurl"]
        self.assertEqual(request["WFHTTPMethod"], "POST")
        self.assertEqual(request["WFHTTPBodyType"], "File")
        self.assertEqual(source(request["WFRequestVariable"]), p["getitemfromlist"]["UUID"])
        headers = {row["WFKey"]["Value"]["string"]: row["WFValue"]
                   for row in request["WFHTTPHeaders"]["Value"]["WFDictionaryFieldValueItems"]}
        self.assertEqual(headers["Authorization"]["Value"]["string"], "Bearer \ufffc")
        self.assertEqual(headers["Content-Type"]["Value"]["string"], "application/octet-stream")
        checks = {a["WFMatchTextPattern"]: a for kind, a in actions(workflow) if kind == "text.match"}
        upload_guards = guards(workflow, "downloadurl")
        for pattern in [shortcuts.TOKEN, shortcuts.ENDPOINT, shortcuts.RECORDING]:
            self.assertEqual(upload_guards[checks[pattern]["UUID"]]["WFCondition"], 100)
        self.assertEqual(source(headers["X-Handover-Recording"]), checks[shortcuts.RECORDING]["UUID"])
        self.assertEqual(source(p["detect.text"]["WFInput"]), request["UUID"])
        ack = checks[shortcuts.SAVED]
        self.assertTrue(ack["WFMatchTextCaseSensitive"])
        self.assertEqual(source(ack["text"]), p["detect.text"]["UUID"])
        self.assertNotIn("file.delete", p)
        self.assertEqual(guards(workflow, "appendvariable")[ack["UUID"]]["WFCondition"], 100)
        self.assertEqual(guards(workflow, "notification")[ack["UUID"]]["WFCondition"], 101)
        self.assertEqual(p["appendvariable"]["WFInput"], request["WFRequestVariable"])
        self.assertTrue(matches(shortcuts.SAVED, "saved"))
        for response in ["", "not saved", "saved\n", "saved ", "SAVED", '{"status":"saved"}']:
            self.assertFalse(matches(shortcuts.SAVED, response))

    def test_sent_is_a_local_subfolder_outside_the_queue(self):
        for flow in (shortcuts.sync(), shortcuts.sync("https://local.test")):
            p = dict(actions(flow))
            self.assertNotIn("file.delete", p)
            self.assertNotIn("documentpicker.save", p)
            self.assertEqual(sum(kind == "file.move" for kind, _ in actions(flow)), 1)
            listing = p["file.getfoldercontents"]
            sent, move = p["file.createfolder"], p["file.move"]
            self.assertFalse(listing["Recursive"])
            self.assertEqual(sent["WFFolder"], listing["WFFolder"])
            self.assertEqual(sent["WFFilePath"]["Value"]["string"], "Sent")
            self.assertEqual(source(move["WFFolder"]), sent["UUID"])
            self.assertFalse(move["WFReplaceExisting"])
            self.assertEqual(source(move["WFFile"]), "Repeat Item")
            bucket = p["appendvariable"]["WFVariableName"]
            self.assertEqual(bucket, p["setvariable"]["WFVariableName"])
            repeats = [(i, a) for i, (kind, a) in enumerate(actions(flow)) if kind == "repeat.each"]
            self.assertEqual([a["WFControlFlowMode"] for _, a in repeats], [0, 2, 0, 2])
            self.assertEqual(source(repeats[0][1]["WFInput"]), listing["UUID"])
            self.assertEqual(source(repeats[2][1]["WFInput"]), bucket)
            order = [kind for kind, _ in actions(flow)]
            self.assertEqual(order.count("appendvariable"), 1)
            self.assertEqual(order[order.index("setvariable") - 1], "nothing")
            self.assertLess(order.index("setvariable"), repeats[0][0])
            self.assertLess(order.index("downloadurl"), order.index("appendvariable"))
            self.assertLess(order.index("appendvariable"), repeats[1][0])
            self.assertLess(repeats[1][0], order.index("file.createfolder"))
            self.assertLess(repeats[2][0], order.index("file.move"))
            self.assertLess(order.index("file.move"), repeats[3][0])
            for kind in ("file.createfolder", "file.move"):
                self.assertEqual(guards(flow, kind)[bucket]["WFCondition"], 100)
            self.assertEqual(guards(flow, "file.move")[sent["UUID"]]["WFCondition"], 100)
            self.assert_home_only(flow, "appendvariable")


if __name__ == "__main__":
    unittest.main()
