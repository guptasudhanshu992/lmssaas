// UI enhancements: navbar scroll shadow/shrink and small UX polish
(function(){
  const nav = document.querySelector('.site-navbar');
  if(!nav) return;

  const onScroll = () => {
    if(window.scrollY > 8){
      nav.classList.add('is-scrolled');
    } else {
      nav.classList.remove('is-scrolled');
    }
  };

  window.addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  // Active nav fallback based on current path
  try {
    const path = window.location.pathname;
    document.querySelectorAll('.primary-nav .nav-link').forEach((a) => {
      const href = a.getAttribute('href');
      if (href && path.startsWith(href)) {
        a.classList.add('active');
        a.setAttribute('aria-current', 'page');
      }
    });
  } catch(_){}

  // Mobile nav toggle (vanilla)
  const toggle = document.querySelector('.nav-toggle');
  const collapse = document.getElementById('navbarNav');
  if(toggle && collapse){
    const toggleNav = () => {
      const open = collapse.classList.toggle('show');
      toggle.setAttribute('aria-expanded', String(open));
    };
    toggle.addEventListener('click', toggleNav);
  }

  // Minimal modal helpers
  window.UI = window.UI || {};
  window.UI.showModal = (id) => {
    const el = document.getElementById(id);
    if(!el) return;
    el.classList.add('show');
    el.setAttribute('aria-hidden', 'false');
  };
  window.UI.hideModal = (id) => {
    const el = document.getElementById(id);
    if(!el) return;
    el.classList.remove('show');
    el.setAttribute('aria-hidden', 'true');
  };
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-dismiss="modal"], .btn-close');
    if(btn){
      const modal = btn.closest('.modal');
      if(modal) UI.hideModal(modal.id);
    }
  });

  // Toast helper
  window.UI.toast = (message, type = 'info', timeout = 5000) => {
    try{
      const container = document.getElementById('toast-container');
      if(!container) return;
      const toast = document.createElement('div');
      toast.className = `toast toast-${type}`;
      toast.setAttribute('role','status');
      toast.innerHTML = `
        <button type="button" class="btn-close" aria-label="Close"></button>
        <div>${message}</div>
      `;
      container.appendChild(toast);
      // show
      requestAnimationFrame(() => toast.classList.add('show'));
      // close on click
      toast.querySelector('.btn-close').addEventListener('click', () => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 150);
      });
      // auto hide
      setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 150);
      }, Math.max(1000, timeout|0));
    } catch(err){ console.error('Toast error', err); }
  };

  // Generic collapse toggle handler (data-target="#id")
  document.addEventListener('click', (e) => {
    const trigger = e.target.closest('[data-target]');
    if(!trigger) return;
    if(trigger.matches('.dropdown-toggle')) return; // let dropdown handler manage
    const targetSel = trigger.getAttribute('data-target');
    if(!targetSel) return;
    const panel = document.querySelector(targetSel);
    if(!panel) return;
    e.preventDefault();
    const expanded = trigger.getAttribute('aria-expanded') === 'true';
    trigger.setAttribute('aria-expanded', String(!expanded));
    const parentSel = panel.getAttribute('data-parent');
    if(parentSel){
      document.querySelectorAll(parentSel + ' .collapse').forEach(el => {
        if(el !== panel) el.classList.remove('show');
      });
    }
    panel.classList.toggle('show');
  });

  // Dropdowns (theme)
  document.addEventListener('click', (e) => {
    const toggle = e.target.closest('.dropdown-toggle');
    const anyOpen = document.querySelectorAll('.dropdown.open');
    if(toggle){
      e.preventDefault();
      const dd = toggle.closest('.dropdown');
      const isOpen = dd.classList.toggle('open');
      toggle.setAttribute('aria-expanded', String(isOpen));
      // close others
      anyOpen.forEach(d => { if(d !== dd) d.classList.remove('open'); });
      return;
    }
    // click outside closes any
    if(!e.target.closest('.dropdown')){
      anyOpen.forEach(d => d.classList.remove('open'));
      document.querySelectorAll('.dropdown-toggle[aria-expanded="true"]').forEach(t => t.setAttribute('aria-expanded','false'));
    }
  });
  document.addEventListener('keydown', (e) => {
    if(e.key === 'Escape'){
      document.querySelectorAll('.dropdown.open').forEach(d => d.classList.remove('open'));
      document.querySelectorAll('.dropdown-toggle[aria-expanded="true"]').forEach(t => t.setAttribute('aria-expanded','false'));
    }
  });
})();
