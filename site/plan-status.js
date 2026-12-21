/* Viral Post Ideas: shows the signed-in account's plan (e.g. "AppSumo Lifetime Plan — Active")
   in the header badge and the Plan & Billing panel on /redeem/, /pro/, /pricing/ and /account/. */
(function () {
  var API = 'https://viralpostideas-api.daniel-c52.workers.dev';
  function tok() { try { return localStorage.getItem('vpi_token') || ''; } catch (e) { return ''; } }
  function fmtDate(t) {
    if (!t) return '';
    try { return new Date(t * 1000).toLocaleString('en-US', { timeZone: 'America/New_York', year: 'numeric', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit' }) + ' ET'; } catch (e) { return ''; }
  }
  function badgeText(u) {
    var pi = u && u.plan_info;
    if (!pi) return '';
    if (pi.lifetime) return (pi.source === 'appsumo' ? 'AppSumo Lifetime Plan' : 'Lifetime Plan') + ' — Active';
    if (pi.plan === 'pro_monthly') return 'Pro Monthly — Active';
    return '';
  }
  function render(user) {
    var badge = document.getElementById('plan-badge');
    var panel = document.getElementById('plan-status');
    var navAcc = document.getElementById('nav-account');
    var bt = badgeText(user);
    if (badge) { badge.textContent = bt; badge.hidden = !bt; }
    if (navAcc && user) navAcc.textContent = 'Account';
    if (!panel) return;
    if (!user) { panel.hidden = true; return; }
    var pi = user.plan_info || {};
    var set = function (id, v) { var el = document.getElementById(id); if (el) el.textContent = v || ''; };
    var pb = document.getElementById('ps-badge');
    if (pb) {
      pb.textContent = bt || 'Free Plan';
      pb.style.background = pi.active ? '#047857' : '#64748b';
    }
    set('ps-title', pi.lifetime ? (pi.source === 'appsumo' ? 'Your AppSumo Lifetime Plan is active' : 'Your Lifetime Plan is active') : 'Plan & Billing');
    set('ps-email', user.email + (user.name ? ' (' + user.name + ')' : ''));
    set('ps-plan', pi.plan_name || user.plan);
    set('ps-access', pi.access || '');
    set('ps-status', pi.active ? 'Active' : 'Free — no paid plan active');
    var st = document.getElementById('ps-status'); if (st) st.style.color = pi.active ? '#047857' : '#64748b';
    set('ps-code', pi.redeemed_code || '');
    set('ps-date', fmtDate(pi.redeemed_at));
    var cl = document.getElementById('ps-code-l'), dl = document.getElementById('ps-date-l');
    if (cl) cl.hidden = !pi.redeemed_code; var pc = document.getElementById('ps-code'); if (pc) pc.hidden = !pi.redeemed_code;
    if (dl) dl.hidden = !pi.redeemed_at; var pd = document.getElementById('ps-date'); if (pd) pd.hidden = !pi.redeemed_at;
    set('ps-feat', (pi.features && pi.features.length) ? pi.features.join(', ') : 'Upgrade or redeem an AppSumo code to unlock Pro features');
    panel.hidden = false;
  }
  async function refresh() {
    if (!tok()) { render(null); return null; }
    try {
      var h = { Authorization: 'Bearer ' + tok() };
      var r = await fetch(API + '/api/me', { headers: h, cache: 'no-store' });
      var d = await r.json().catch(function () { return {}; });
      if (r.status === 401 || !d.user) { render(null); return null; }
      render(d.user);
      return d.user;
    } catch (e) { return null; }
  }
  window.VPIPlan = { render: render, refresh: refresh, badgeText: badgeText };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', refresh); else refresh();
})();
