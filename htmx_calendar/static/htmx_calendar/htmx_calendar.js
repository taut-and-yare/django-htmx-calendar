(function () {
  'use strict';

  // Dropdowns are handled by delegation on the document, so containers
  // inserted by an HTMX swap work without being re-initialised.
  function closeDropdown(container) {
    container.classList.remove('cal-open');
    var trigger = container.querySelector('[data-cal-dropdown]');
    if (trigger) trigger.setAttribute('aria-expanded', 'false');
  }

  function closeDropdownsExcept(container) {
    document
      .querySelectorAll('[data-cal-dropdown-container].cal-open')
      .forEach(function (open) {
        if (open !== container) closeDropdown(open);
      });
  }

  function initDropdowns() {
    document.addEventListener('click', function (e) {
      var trigger = e.target.closest && e.target.closest('[data-cal-dropdown]');
      var container = trigger && trigger.closest('[data-cal-dropdown-container]');

      // Any click outside a trigger closes every open menu — including a
      // click on a menu item, which activates it and then closes the menu.
      closeDropdownsExcept(container);
      if (!container) return;

      var open = container.classList.toggle('cal-open');
      trigger.setAttribute('aria-expanded', String(open));
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') closeDropdownsExcept(null);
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
    var groupsEl = form.querySelector('[data-cal-show-if-groups]');
    var unavailEls = form.querySelectorAll('[data-cal-hide-if-unavail]');
    var titleInput = form.querySelector('[name=title]');
    // Translated server-side; the literal is only a fallback for a form
    // rendered without the attribute.
    var unavailableTitle = form.dataset.calUnavailableTitle || 'Not available';

    function update() {
      var typeChecked = form.querySelector('[name=event_type]:checked');
      var isRecurrent = typeChecked && typeChecked.value === 'recurrent';
      var unavailCb = form.querySelector('[name=unavailability]');
      var isUnavail = unavailCb && unavailCb.checked;

      if (recurrentEl) recurrentEl.style.display = isRecurrent ? '' : 'none';
      var audienceChecked = form.querySelector('[name=audience]:checked');
      var isGroups = audienceChecked && audienceChecked.value === 'groups';
      if (groupsEl) groupsEl.style.display = isGroups ? '' : 'none';
      unavailEls.forEach(function (el) { el.style.display = isUnavail ? 'none' : ''; });

      if (titleInput) {
        if (isUnavail) {
          titleInput.value = unavailableTitle;
        } else if (titleInput.value === unavailableTitle) {
          titleInput.value = '';
        }
      }
    }

    form.addEventListener('change', function (e) {
      if (e.target.name === 'event_type' || e.target.name === 'unavailability' || e.target.name === 'audience') update();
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

  // django-recurrence builds its widgets once, on page load. A form loaded
  // into the modal later needs them built again. The widget hides its
  // textarea once built, which is how already-built fields are skipped (a
  // host page may run its own re-init on the same swap).
  function initRecurrenceWidgets() {
    if (typeof window.initRecurrenceWidget !== 'function' || !window.django) return;
    document
      .querySelectorAll('textarea.recurrence-widget:not(.hidden)')
      .forEach(function (field) {
        window.initRecurrenceWidget(window.django.jQuery(field));
      });
  }

  function initEventForms() {
    document.querySelectorAll('[data-cal-event-form]').forEach(function (form) {
      if (form.dataset.calFormInit) return;
      form.dataset.calFormInit = '1';
      initEventForm(form);
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    initDropdowns();
    initEventForms();
    initModal();
  });

  // Re-init after HTMX swaps (modal form loaded dynamically). Scanning from
  // the document rather than e.detail.target is deliberate: on an outerHTML
  // swap that target has already been detached from the DOM.
  document.addEventListener('htmx:afterSwap', function () {
    initRecurrenceWidgets();
    initEventForms();
  });
})();
