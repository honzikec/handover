import { createLauncher } from './launcher.mjs';

const launch = createLauncher(chrome);

function openWidget() {
  launch().catch(() => chrome.runtime.openOptionsPage());
}

chrome.action.onClicked.addListener(openWidget);
chrome.commands.onCommand.addListener(command => {
  if (command === 'open-handover') openWidget();
});
chrome.runtime.onInstalled.addListener(({ reason }) => {
  if (reason === 'install') chrome.runtime.openOptionsPage();
});
chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (message !== 'launch' || sender.id !== chrome.runtime.id) return;
  launch().then(() => respond(true), () => respond(false));
  return true;
});
