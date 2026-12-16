// The same public version source is used on every page, including login.
// UI standard: the version appears exactly once, in the header right after the application name;
// commit and branch only as a tooltip. Pages without a header show it in the footer.
fetch('/api/version').then(response => {
  if (!response.ok) throw new Error('Version unavailable');
  return response.json();
}).then(({version, commit, branch, dirty}) => {
  // Running state from the build information; a checkout without installation has none.
  const parts = [commit?.slice(0, 7), dirty && 'dirty', branch].filter(Boolean);
  const brand = document.querySelector('header > strong');
  const label = document.createElement(brand ? 'small' : 'footer');
  label.className = 'app-version';
  label.textContent = `v${version}`;
  if (parts.length) label.title = parts.join(', ');
  if (brand) brand.after(label); else document.body.append(label);
}).catch(() => { /* Offline mode must not interrupt live controls. */ });
