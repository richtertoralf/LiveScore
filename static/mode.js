// Umschalter Hell/Dunkel: eine Auswahl je Browser für alle Seiten der Anwendung, ohne Serverzustand.
// Das Kopfskript der Seite setzt data-mode vor dem ersten Zeichnen aus localStorage („rp-mode“);
// dieses Modul setzt den Umschalter ins Kopfband. Er nennt das Ziel und wechselt ohne Neuladen.
import { t } from './i18n.js';
const root = document.documentElement;
const button = document.createElement('button');
button.type = 'button'; button.id = 'mode-toggle';
const label = () => { button.textContent = t(root.getAttribute('data-mode') === 'light' ? 'Dunkel' : 'Hell'); };
button.onclick = () => {
  const next = root.getAttribute('data-mode') === 'light' ? 'dark' : 'light';
  root.setAttribute('data-mode', next);
  try { localStorage.setItem('rp-mode', next); } catch (e) { /* Ohne localStorage gilt die Auswahl bis zum Neuladen. */ }
  label();
};
label();
const languages = document.querySelector('#languages');
if (languages) languages.after(button); else document.querySelector('header').append(button);
