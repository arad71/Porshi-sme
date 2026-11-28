/* Platform admin console. Talks only to /api/admin/*. All text from the server is inserted with
   textContent (never innerHTML): shop and staff names are typed by shop users. */
(function () {
  'use strict';
  var KEY = 'hk.admin.token';
  var TYPES = { retail: 'খুচরা দোকান', wholesale: 'পাইকারি', hardware: 'হার্ডওয়্যার/ইলেকট্রিক', agri: 'কৃষি উপকরণ',
    clothing: 'কাপড়', restaurant: 'রেস্টুরেন্ট', pharmacy: 'ফার্মেসি', other: 'অন্যান্য' };
  var PLANS = { basic: 'বেসিক ৳৫০০', business: 'বিজনেস ৳১,০০০', pro: 'প্রো ৳২,০০০' };
  var ACTIONS = { 'shop.create': 'দোকান তৈরি', 'shop.update': 'তথ্য বদল', 'owner.add': 'মালিক যোগ', 'owner.promote': 'মালিক করা হয়েছে',
    'owner.remove': 'মালিক বাদ', 'owner.demote': 'মালিক থেকে কর্মচারী', 'user.reset_password': 'পাসওয়ার্ড রিসেট', 'admin.login': 'লগইন' };

  var $ = function (id) { return document.getElementById(id); };
  var token = sessionStorage.getItem(KEY);
  var currentShop = null;

  function el(tag, props, kids) {
    var n = document.createElement(tag);
    if (props) Object.keys(props).forEach(function (k) {
      if (k === 'text') n.textContent = props[k];
      else if (k === 'cls') n.className = props[k];
      else if (k.slice(0, 2) === 'on') n.addEventListener(k.slice(2), props[k]);
      else n.setAttribute(k, props[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.append(c); });
    return n;
  }

  function api(method, path, body) {
    return fetch('/api/admin' + path, {
      method: method,
      headers: Object.assign({ 'Content-Type': 'application/json' }, token ? { Authorization: 'Bearer ' + token } : {}),
      body: body === undefined ? undefined : JSON.stringify(body),
    }).then(function (r) {
      if (r.status === 401 && path !== '/login') { signOut(); throw new Error('আবার লগইন করুন'); }
      if (r.status === 204) return null;
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : (r.status === 422 ? 'ঘরগুলো ঠিকমতো পূরণ করুন' : 'সমস্যা হয়েছে'));
        return d;
      });
    });
  }

  function showErr(form, e) { var p = form.querySelector('.err'); p.textContent = e ? e.message : ''; p.hidden = !e; }
  function val(form, name) { var v = form.elements[name].value.trim(); return v === '' ? null : v; }

  function fillSelect(sel, map) {
    sel.innerHTML = '';
    Object.keys(map).forEach(function (k) { sel.append(el('option', { value: k, text: map[k] })); });
  }
  document.querySelectorAll('select[name=business_type]').forEach(function (s) { fillSelect(s, TYPES); });
  document.querySelectorAll('select[name=plan]').forEach(function (s) { fillSelect(s, PLANS); });
  document.querySelectorAll('[data-close]').forEach(function (b) { b.addEventListener('click', function () { b.closest('dialog').close(); }); });

  // ---------------- auth ----------------
  function signOut() { token = null; sessionStorage.removeItem(KEY); $('app-view').hidden = true; $('login-view').hidden = false; }
  $('logout').onclick = signOut;
  $('login-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = e.target, err = $('login-err'); err.hidden = true;
    api('POST', '/login', { phone: f.phone.value.trim(), password: f.password.value })
      .then(function (d) { token = d.access_token; sessionStorage.setItem(KEY, token); f.reset(); start(d.admin); })
      .catch(function (x) { err.textContent = x.message; err.hidden = false; });
  });

  function start(admin) {
    $('login-view').hidden = true; $('app-view').hidden = false;
    $('admin-name').textContent = admin.name;
    loadStats(); loadShops();
  }

  // ---------------- list ----------------
  function loadStats() {
    api('GET', '/stats').then(function (s) {
      var box = $('stats'); box.innerHTML = '';
      [['মোট দোকান', s.shops], ['চালু', s.active], ['বেসিক', s.by_plan.basic || 0], ['বিজনেস', s.by_plan.business || 0],
       ['প্রো', s.by_plan.pro || 0], ['ব্যবহারকারী', s.users]].forEach(function (x) {
        box.append(el('div', { cls: 'stat' }, [el('span', { cls: 'muted small', text: x[0] }), el('b', { text: String(x[1]) })]));
      });
    }).catch(function () {});
  }

  var timer;
  $('search').addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(loadShops, 250); });
  $('status').addEventListener('change', loadShops);

  function loadShops() {
    var q = encodeURIComponent($('search').value.trim()), st = $('status').value;
    api('GET', '/shops?q=' + q + (st ? '&status=' + st : '')).then(function (list) {
      var tb = $('rows'); tb.innerHTML = '';
      $('empty').hidden = list.length > 0;
      list.forEach(function (s) {
        var owners = el('td', null, s.owners.map(function (o) { return el('div', null, [el('span', { text: o.name }), el('span', { cls: 'sub', text: ' ' + o.phone })]); }));
        tb.append(el('tr', { onclick: function () { openShop(s.id); }, tabindex: '0', onkeydown: function (e) { if (e.key === 'Enter') openShop(s.id); } }, [
          el('td', { text: String(s.id) }),
          el('td', null, [el('div', { text: s.name }), el('div', { cls: 'sub', text: [TYPES[s.business_type] || s.business_type, s.address].filter(Boolean).join(' · ') })]),
          el('td', null, [el('span', { cls: 'badge b-' + s.plan, text: s.plan })]),
          el('td', null, [el('span', { cls: 'badge ' + (s.active ? 'b-on' : 'b-off'), text: s.active ? 'চালু' : 'স্থগিত' })]),
          owners,
          el('td', { text: String(s.staff_count) }),
          el('td', { cls: 'sub', text: s.website || '—' }),
          el('td', { cls: 'sub', text: s.created_at.slice(0, 10) }),
        ]));
      });
    }).catch(function (e) { $('empty').textContent = e.message; $('empty').hidden = false; });
  }

  // ---------------- create ----------------
  $('new-shop').onclick = function () { var f = $('create-form'); f.reset(); showErr(f); $('create-dlg').showModal(); };
  $('create-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = e.target, btn = f.querySelector('[type=submit]'); showErr(f); btn.disabled = true;
    api('POST', '/shops', {
      business_name: val(f, 'business_name'), business_type: f.business_type.value, plan: f.plan.value,
      address: val(f, 'address'), phone: val(f, 'phone'), notes: val(f, 'notes'),
      owner: { name: val(f, 'owner_name'), phone: val(f, 'owner_phone'), password: val(f, 'owner_password') },
    }).then(function (r) {
      $('create-dlg').close(); loadShops(); loadStats();
      if (r.owner.temporary_password) showPassword(r.owner, 'দোকান তৈরি হয়েছে — ' + r.shop.name);
      else alert(r.owner.existing_account
        ? 'দোকান তৈরি হয়েছে। ' + r.owner.phone + ' নম্বরের আগের অ্যাকাউন্ট দিয়েই মালিক লগইন করবেন।'
        : 'দোকান তৈরি হয়েছে। মালিক আপনার দেওয়া পাসওয়ার্ড দিয়ে লগইন করে নিজের পাসওয়ার্ড বেছে নেবেন।');
    }).catch(function (x) { showErr(f, x); }).then(function () { btn.disabled = false; });
  });

  function showPassword(person, title) {
    $('pw-title').textContent = title;
    $('pw-text').textContent = person.name + ' (' + person.phone + ') — অস্থায়ী পাসওয়ার্ড:';
    $('pw-value').textContent = person.temporary_password;
    $('pw-dlg').showModal();
  }
  $('pw-copy').onclick = function () {
    navigator.clipboard && navigator.clipboard.writeText($('pw-value').textContent).then(function () { $('pw-copy').textContent = 'কপি হয়েছে'; setTimeout(function () { $('pw-copy').textContent = 'কপি'; }, 1500); });
  };

  // ---------------- detail ----------------
  function openShop(id) {
    api('GET', '/shops/' + id).then(function (s) {
      currentShop = s;
      $('shop-title').textContent = '#' + s.id + ' ' + s.name;
      var f = $('edit-form'); showErr(f);
      f.business_name.value = s.name; f.business_type.value = s.business_type; f.plan.value = s.plan;
      f.address.value = s.address || ''; f.phone.value = s.phone || ''; f.notes.value = s.notes || ''; f.active.checked = s.active;
      $('owner-form').reset(); showErr($('owner-form'));
      renderPeople(s);
      loadShopLog(s.id);
      if (!$('shop-dlg').open) $('shop-dlg').showModal();
    }).catch(function (e) { alert(e.message); });
  }

  function renderPeople(s) {
    var ul = $('people'); ul.innerHTML = '';
    var owners = s.members.filter(function (m) { return m.role === 'owner'; }).length;
    s.members.forEach(function (m) {
      var isOwner = m.role === 'owner';
      var buttons = [];
      if (isOwner && owners > 1) {
        buttons.push(el('button', { cls: 'btn small ghost', type: 'button', text: 'কর্মচারী করুন', onclick: function () { removeOwner(m, true); } }));
        buttons.push(el('button', { cls: 'btn small danger', type: 'button', text: 'বাদ দিন', onclick: function () { removeOwner(m, false); } }));
      }
      if (!isOwner) buttons.push(el('button', { cls: 'btn small', type: 'button', text: 'মালিক করুন', onclick: function () { makeOwner(m); } }));
      buttons.push(el('button', { cls: 'btn small ghost', type: 'button', text: 'পাসওয়ার্ড রিসেট', onclick: function () { resetPw(m); } }));
      ul.append(el('li', null, [
        el('div', { cls: 'who' }, [el('div', { text: m.name }), el('div', { cls: 'muted small', text: m.phone + (m.must_change_password ? ' · প্রথম লগইন বাকি' : '') })]),
        el('span', { cls: 'role badge ' + (isOwner ? 'b-business' : 'b-basic'), text: isOwner ? 'মালিক' : 'কর্মচারী' }),
      ].concat(buttons)));
    });
  }

  function refresh() { openShop(currentShop.id); loadShops(); loadStats(); }

  function makeOwner(m) {
    if (!confirm(m.name + ' কে এই দোকানের মালিক করবেন?')) return;
    api('POST', '/shops/' + currentShop.id + '/owners', { name: m.name, phone: m.phone }).then(refresh).catch(function (e) { alert(e.message); });
  }
  function removeOwner(m, keep) {
    if (!confirm(keep ? m.name + ' মালিক থেকে কর্মচারী হবেন। ঠিক আছে?' : m.name + ' এই দোকানে আর ঢুকতে পারবেন না। ঠিক আছে?')) return;
    api('DELETE', '/shops/' + currentShop.id + '/owners/' + m.user_id + (keep ? '?keep_as_staff=true' : '')).then(refresh).catch(function (e) { alert(e.message); });
  }
  function resetPw(m) {
    if (!confirm(m.name + ' (' + m.phone + ') এর পাসওয়ার্ড রিসেট করবেন? তিনি সব ডিভাইস থেকে লগআউট হবেন।')) return;
    api('POST', '/users/' + m.user_id + '/reset-password').then(function (r) { showPassword(r, 'পাসওয়ার্ড রিসেট হয়েছে'); refresh(); })
      .catch(function (e) { alert(e.message); });
  }

  $('edit-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = e.target; showErr(f);
    if (currentShop.active && !f.active.checked && !confirm('দোকান স্থগিত করলে মালিক ও কর্মচারীরা লগইন করতে পারবেন না এবং ওয়েবসাইট বন্ধ হবে। ঠিক আছে?')) return;
    api('PUT', '/shops/' + currentShop.id, {
      business_name: val(f, 'business_name'), business_type: f.business_type.value, plan: f.plan.value,
      address: val(f, 'address'), phone: val(f, 'phone'), notes: val(f, 'notes'), active: f.active.checked,
    }).then(refresh).catch(function (x) { showErr(f, x); });
  });

  $('owner-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var f = e.target; showErr(f);
    api('POST', '/shops/' + currentShop.id + '/owners', { name: val(f, 'name'), phone: val(f, 'phone'), password: val(f, 'password') })
      .then(function (r) {
        f.reset(); refresh();
        if (r.temporary_password) showPassword(r, 'নতুন মালিক যোগ হয়েছে');
      }).catch(function (x) { showErr(f, x); });
  });

  function loadShopLog(id) {
    api('GET', '/audit?limit=30&business_id=' + id).then(function (rows) {
      var ul = $('shop-log'); ul.innerHTML = '';
      rows.forEach(function (r) {
        ul.append(el('li', null, [el('b', { text: ACTIONS[r.action] || r.action }), el('span', { text: ' · ' + (r.admin || '') + ' · ' + r.created_at.replace('T', ' ') + (r.detail ? ' · ' + r.detail : '') })]));
      });
    }).catch(function () {});
  }

  // ---------------- boot ----------------
  if (token) api('GET', '/me').then(start).catch(signOut);
  else signOut();
})();
