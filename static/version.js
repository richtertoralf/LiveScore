// The same public version source is used on every page, including login.
fetch('/api/version').then(response => {
  if (!response.ok) throw new Error('Version unavailable');
  return response.json();
}).then(({version, commit, branch, dirty}) => {
  // Running state from the build information; a checkout without installation has none.
  const parts = [commit?.slice(0, 7), dirty && 'dirty', branch].filter(Boolean);
  const footer = document.createElement('footer');
  footer.className = 'app-version';
  footer.textContent = `LiveScore v${version}` + (parts.length ? ` (${parts.join(', ')})` : '');
  document.body.append(footer);
}).catch(() => { /* Offline mode must not interrupt live controls. */ });
