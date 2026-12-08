/*
 * FedSecure password helpers, used by the app login page and every admin panel page:
 *  1. "Show / Hide" eye button inside every password box.
 *  2. "Suggest strong password" under every NEW-password box (change password,
 *     add user, set password). It fills the new password + confirmation boxes
 *     with a random password that meets Django's password rules.
 */
(function () {
  var EYE = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>';
  var EYE_OFF = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';

  // New-password boxes (Django field ids) and the confirmation box that goes with each.
  var NEW_PASSWORD_PAIRS = {
    'id_new_password1': 'id_new_password2',   // Change password
    'id_password1': 'id_password2'            // Add user / set a user's password
  };

  function addStyles() {
    if (document.getElementById('fs-pw-style')) return;
    var css =
      '.fs-pw-wrap{position:relative;display:inline-block;max-width:100%;vertical-align:middle}' +
      '.fs-pw-wrap.fs-pw-full{display:block;width:100%}' +
      '.fs-pw-wrap input{padding-right:44px !important;box-sizing:border-box}' +
      '.fs-pw-wrap.fs-pw-full input{width:100%}' +
      '.fs-pw-btn{position:absolute;right:6px;top:50%;transform:translateY(-50%);' +
      'width:32px;height:32px;display:flex;align-items:center;justify-content:center;' +
      'background:transparent;border:none;border-radius:6px;cursor:pointer;padding:0;margin:0;' +
      'color:#8899bb;transition:color .2s,background .2s}' +
      '.fs-pw-btn:hover{color:#00d4ff;background:rgba(0,212,255,.08)}' +
      '.fs-pw-btn:focus-visible{outline:2px solid #00d4ff;outline-offset:1px}' +
      '.fs-pw-btn.is-on{color:#00d4ff}' +
      /* Suggest strong password */
      '.fs-suggest{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:10px 0 4px}' +
      '.fs-suggest-btn,.fs-copy-btn{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;' +
      'border-radius:8px;font:600 12px "Space Grotesk",system-ui,sans-serif;cursor:pointer;transition:all .2s;' +
      'background:rgba(0,212,255,.1);color:#00d4ff;border:1px solid rgba(0,212,255,.35)}' +
      '.fs-suggest-btn:hover,.fs-copy-btn:hover{background:rgba(0,212,255,.2)}' +
      '.fs-copy-btn{background:transparent;color:#8899bb;border-color:#243352}' +
      '.fs-copy-btn:hover{color:#e8eeff;background:#161d35}' +
      '.fs-copy-btn.done{color:#00ff88;border-color:rgba(0,255,136,.4)}' +
      '.fs-suggest-value{font:500 13px "JetBrains Mono",ui-monospace,monospace;color:#e8eeff;' +
      'background:#161d35;border:1px solid #243352;border-radius:6px;padding:5px 10px;letter-spacing:.5px;user-select:all}' +
      '.fs-suggest-note{flex-basis:100%;font-size:12px;color:#00ff88}';
    var s = document.createElement('style');
    s.id = 'fs-pw-style';
    s.textContent = css;
    document.head.appendChild(s);
  }

  // ---------------------------------------------------------------- show / hide
  function setShown(input, show) {
    var btn = input._fsEyeBtn;
    input.type = show ? 'text' : 'password';
    if (!btn) return;
    btn.innerHTML = show ? EYE_OFF : EYE;
    btn.title = show ? 'Hide password' : 'Show password';
    btn.setAttribute('aria-label', btn.title);
    btn.setAttribute('aria-pressed', show ? 'true' : 'false');
    btn.classList.toggle('is-on', show);
  }

  function attachEye(input) {
    if (input.dataset.fsPw) return;
    input.dataset.fsPw = '1';

    var wrap = document.createElement('span');
    wrap.className = 'fs-pw-wrap';
    // Boxes that fill their row (login pages) keep filling it.
    if (input.offsetWidth && input.parentNode && input.offsetWidth >= input.parentNode.clientWidth - 2) {
      wrap.classList.add('fs-pw-full');
    }
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);

    var btn = document.createElement('button');
    btn.type = 'button';               // never submits the form
    btn.className = 'fs-pw-btn';
    wrap.appendChild(btn);
    input._fsEyeBtn = btn;
    setShown(input, false);

    btn.addEventListener('click', function () {
      var pos = input.selectionStart;
      setShown(input, input.type === 'password');
      input.focus();
      try { input.setSelectionRange(pos, pos); } catch (e) { /* not supported everywhere */ }
    });

    // Hide the text again when the form is sent, so the browser saves it as a password.
    if (input.form) {
      input.form.addEventListener('submit', function () { setShown(input, false); });
    }
  }

  // ---------------------------------------------------------------- suggest password
  function randomInt(max) {
    // Cryptographically secure random number 0..max-1
    var a = new Uint32Array(1), limit = Math.floor(0x100000000 / max) * max;
    do { window.crypto.getRandomValues(a); } while (a[0] >= limit);
    return a[0] % max;
  }

  function pick(chars) { return chars.charAt(randomInt(chars.length)); }

  function generatePassword() {
    // 16 characters: upper, lower, digits and symbols, without look-alikes (0/O, 1/l/I).
    var upper = 'ABCDEFGHJKLMNPQRSTUVWXYZ',
        lower = 'abcdefghijkmnpqrstuvwxyz',
        digits = '23456789',
        symbols = '!@#$%&*?-_+=',
        all = upper + lower + digits + symbols,
        chars = [pick(upper), pick(upper), pick(lower), pick(lower), pick(digits), pick(digits), pick(symbols), pick(symbols)];
    while (chars.length < 16) chars.push(pick(all));
    for (var i = chars.length - 1; i > 0; i--) {   // shuffle
      var j = randomInt(i + 1), t = chars[i]; chars[i] = chars[j]; chars[j] = t;
    }
    return chars.join('');
  }

  function copyText(text, done) {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text, done); });
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, done) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); done(); } catch (e) { /* user can still select the text */ }
    document.body.removeChild(ta);
  }

  function attachSuggest(input) {
    var confirmId = NEW_PASSWORD_PAIRS[input.id];
    if (!confirmId || input.dataset.fsSuggest) return;
    input.dataset.fsSuggest = '1';
    var confirm = document.getElementById(confirmId);

    var row = document.createElement('div');
    row.className = 'fs-suggest';
    var gen = document.createElement('button');
    gen.type = 'button';
    gen.className = 'fs-suggest-btn';
    gen.innerHTML = '✨ Suggest strong password';
    row.appendChild(gen);

    // Put the row on its own line right under the password box (before the help text).
    // Django admin forms keep label + box side by side in a .flex-container, so go after that.
    var box = input.closest('.fs-pw-wrap') || input;
    var anchor = input.closest('.flex-container') || box;
    anchor.parentNode.insertBefore(row, anchor.nextSibling);
    if (anchor !== box) {
      // Line the row up with the left edge of the password box.
      var offset = box.getBoundingClientRect().left - row.getBoundingClientRect().left;
      if (offset > 0) row.style.marginLeft = offset + 'px';
    }

    var value, copy, note;
    gen.addEventListener('click', function () {
      var pw = generatePassword();
      input.value = pw;
      if (confirm) confirm.value = pw;
      setShown(input, true);
      if (confirm) setShown(confirm, true);
      [input, confirm].forEach(function (el) {
        if (el) el.dispatchEvent(new Event('input', { bubbles: true }));
      });

      if (!value) {
        value = document.createElement('code');
        value.className = 'fs-suggest-value';
        copy = document.createElement('button');
        copy.type = 'button';
        copy.className = 'fs-copy-btn';
        note = document.createElement('div');
        note.className = 'fs-suggest-note';
        row.appendChild(value); row.appendChild(copy); row.appendChild(note);
        copy.addEventListener('click', function () {
          copyText(value.textContent, function () {
            copy.textContent = '✓ Copied';
            copy.classList.add('done');
          });
        });
      }
      value.textContent = pw;
      copy.textContent = '📋 Copy';
      copy.classList.remove('done');
      gen.innerHTML = '🔄 Suggest another';
      note.textContent = 'Filled into both boxes. Copy it and keep it somewhere safe before saving.';
    });
  }

  // ---------------------------------------------------------------- start
  function init() {
    if (!document.head) return;
    addStyles();
    var boxes = document.querySelectorAll('input[type="password"]');
    for (var i = 0; i < boxes.length; i++) attachEye(boxes[i]);
    for (var k = 0; k < boxes.length; k++) attachSuggest(boxes[k]);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
