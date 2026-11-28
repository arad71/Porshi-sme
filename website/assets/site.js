(function () {
  'use strict';

  // ---------- language (Bangla in the markup, English in data-en) ----------
  var KEY = 'site.lang';
  var BN_DIGITS = '০১২৩৪৫৬৭৮৯';
  var nodes = Array.prototype.slice.call(document.querySelectorAll('[data-en]'));
  nodes.forEach(function (el) { el.setAttribute('data-bn', el.textContent); });
  var lang = 'bn';
  try { lang = localStorage.getItem(KEY) || 'bn'; } catch (e) {}

  function bnNum(s) { return String(s).replace(/\d/g, function (d) { return BN_DIGITS[+d]; }); }
  function tr(bn, en) { return lang === 'en' ? en : bn; }

  function applyLang() {
    document.documentElement.lang = lang;
    nodes.forEach(function (el) { el.textContent = el.getAttribute(lang === 'en' ? 'data-en' : 'data-bn'); });
    document.getElementById('lang').textContent = lang === 'en' ? 'বাংলা' : 'English';
    renderRelease();
    renderContact();
  }
  document.getElementById('lang').addEventListener('click', function () {
    lang = lang === 'en' ? 'bn' : 'en';
    try { localStorage.setItem(KEY, lang); } catch (e) {}
    applyLang();
  });

  // ---------- device detection: highlight the right download ----------
  var ua = navigator.userAgent || '';
  var isAndroid = /Android/i.test(ua);
  var isIOS = /iPhone|iPad|iPod/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  var isMobile = isAndroid || isIOS || /Mobi/i.test(ua);
  var cards = document.querySelector('.dl-grid');
  function first(id) { var el = document.getElementById(id); el.classList.add('highlight'); cards.insertBefore(el, cards.firstChild); }
  if (isAndroid) first('card-android');
  else if (isIOS) first('card-ios');
  if (isMobile) document.getElementById('card-qr').hidden = true;

  // ---------- release info (written by scripts/publish-apk.sh) ----------
  var release = null;
  var apkBtn = document.getElementById('apk-btn');

  function renderRelease() {
    var meta = document.getElementById('apk-meta');
    var soon = document.getElementById('apk-soon');
    var howto = document.getElementById('apk-howto');
    var hasApk = release && release.android_url;
    apkBtn.setAttribute('aria-disabled', hasApk ? 'false' : 'true');
    soon.hidden = !!hasApk;
    howto.hidden = !hasApk;
    if (hasApk) {
      apkBtn.href = release.android_url;
      var v = release.version, size = release.android_size_mb, d = release.updated;
      meta.textContent = lang === 'en'
        ? 'Version ' + v + ' · ' + size + ' MB · updated ' + d
        : 'ভার্সন ' + bnNum(v) + ' · ' + bnNum(size) + ' MB · আপডেট ' + bnNum(d);
    } else {
      meta.textContent = '';
    }
    var iosBtn = document.getElementById('ios-btn');
    if (release && release.ios_url) {
      iosBtn.href = release.ios_url;
      iosBtn.hidden = false;
      document.getElementById('ios-pwa').hidden = true;
    }
    renderQR(hasApk);
  }

  function renderQR(hasApk) {
    var box = document.getElementById('qr');
    if (!box || typeof qrcode !== 'function') return;
    // QR opens the download section on the phone (which then offers the right option for that phone)
    var url = location.origin + '/#download';
    var qr = qrcode(0, 'M');
    qr.addData(url);
    qr.make();
    box.innerHTML = qr.createSvgTag({ cellSize: 4, margin: 0, scalable: true });
    box.setAttribute('title', url);
  }

  // ---------- contact (from config.js) ----------
  function renderContact() {
    var c = window.SITE || {};
    var el = document.getElementById('contact');
    var parts = [];
    if (c.phone) parts.push('<a href="tel:' + c.phone + '">📞 ' + (lang === 'en' ? c.phone : bnNum(c.phone)) + '</a>');
    if (c.whatsapp) parts.push('<a href="https://wa.me/' + c.whatsapp + '" rel="noopener">WhatsApp</a>');
    if (c.email) parts.push('<a href="mailto:' + c.email + '">' + c.email + '</a>');
    el.hidden = parts.length === 0;
    el.innerHTML = parts.length ? tr('যোগাযোগ: ', 'Contact: ') + parts.join(' · ') : '';
  }

  document.getElementById('year').textContent = new Date().getFullYear();

  fetch('/downloads/latest.json', { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .catch(function () { return null; })
    .then(function (data) { release = data; applyLang(); });

  applyLang();
})();
