(function () {
  'use strict';

  function initDropdown(container) {
    var trigger = container.querySelector('[data-cal-dropdown]');
    var menu = container.querySelector('[data-cal-dropdown-menu]');
    if (!trigger || !menu) return;

    function close() {
      container.classList.remove('cal-open');
      trigger.setAttribute('aria-expanded', 'false');
    }

    trigger.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = container.classList.toggle('cal-open');
      trigger.setAttribute('aria-expanded', String(open));
    });

    // Close when any interactive element inside the menu is activated.
    menu.addEventListener('click', function (e) {
      if (e.target.closest('a, button')) close();
    });

    document.addEventListener('click', function (e) {
      if (!container.contains(e.target)) close();
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') close();
    });
  }

  function initDuration(container) {
    var valInput = container.querySelector('[data-cal-duration-val]');
    var unitSelect = container.querySelector('[data-cal-duration-unit]');
    var hidden = container.querySelector('[name=duration]');
    if (!valInput || !unitSelect || !hidden) return;

    function sync() {
      hidden.value = (parseInt(valInput.value, 10) || 0) * (parseInt(unitSelect.value, 10) || 1);
    }
    valInput.addEventListener('input', sync);
    unitSelect.addEventListener('change', sync);
    sync();
  }

  function initEventForm(form) {
    var recurrentEl = form.querySelector('[data-cal-show-if-recurrent]');
    var unavailEls = form.querySelectorAll('[data-cal-hide-if-unavail]');
    var titleInput = form.querySelector('[name=title]');

    function update() {
      var typeChecked = form.querySelector('[name=event_type]:checked');
      var isRecurrent = typeChecked && typeChecked.value === 'recurrent';
      var unavailCb = form.querySelector('[name=unavailability]');
      var isUnavail = unavailCb && unavailCb.checked;

      if (recurrentEl) recurrentEl.style.display = isRecurrent ? '' : 'none';
      unavailEls.forEach(function (el) { el.style.display = isUnavail ? 'none' : ''; });

      if (titleInput) {
        if (isUnavail) {
          titleInput.value = 'Non-disponible';
        } else if (titleInput.value === 'Non-disponible') {
          titleInput.value = '';
        }
      }
    }

    form.addEventListener('change', function (e) {
      if (e.target.name === 'event_type' || e.target.name === 'unavailability') update();
    });

    update();
    initDuration(form);
  }

  function initModal() {
    var dialog = document.getElementById('cal-dialog');
    if (!dialog) return;

    window.addEventListener('open-modal', function () {
      if (!dialog.open) { dialog.showModal(); }
    });

    window.addEventListener('close-modal', function () {
      if (dialog.open) { dialog.close(); }
    });

    dialog.addEventListener('click', function (e) {
      if (e.target === dialog) { dialog.close(); }
    });
  }

  function init(root) {
    root.querySelectorAll('[data-cal-dropdown-container]').forEach(initDropdown);
    root.querySelectorAll('[data-cal-event-form]').forEach(initEventForm);
  }

  document.addEventListener('DOMContentLoaded', function () {
    init(document);
    initModal();
  });

  // Re-init after HTMX swaps (modal form loaded dynamically).
  document.addEventListener('htmx:afterSwap', function (e) {
    init(e.detail.target);
  });
})();
