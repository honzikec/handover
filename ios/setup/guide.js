const url = document.getElementById('endpoint');
const copy = document.getElementById('copy');
url.textContent = new URL('/api/voice', location.origin).href;
copy.onclick = async () => {
  try {
    await navigator.clipboard.writeText(url.textContent);
    copy.textContent = 'Copied';
    setTimeout(() => { copy.textContent = 'Copy'; }, 2000);
  } catch {
    const selection = window.getSelection();
    selection.selectAllChildren(url);
    copy.textContent = 'Selected';
  }
};
