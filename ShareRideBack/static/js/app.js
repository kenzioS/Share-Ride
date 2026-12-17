// Show / Hide button on password fields.
document.addEventListener('click', function (e) {
  var b = e.target.closest('[data-toggle]');
  if (!b) return;
  var input = document.getElementById(b.dataset.toggle);
  var show = input.type === 'password';
  input.type = show ? 'text' : 'password';
  b.textContent = show ? 'Hide' : 'Show';
});

// Upcoming / Past tabs (My trips and My bookings).
document.addEventListener('click', function (e) {
  var tab = e.target.closest('[data-tab]');
  if (!tab) return;
  var group = tab.closest('[data-tabs]');
  if (!group) return;

  group.querySelectorAll('[data-tab]').forEach(function (button) {
    button.setAttribute('aria-selected', String(button === tab));
  });

  document.querySelectorAll('[data-tab-panel]').forEach(function (panel) {
    panel.hidden = panel.dataset.tabPanel !== tab.dataset.tab;
  });
});

// Styled confirmation dialog for cancel buttons (instead of the browser's plain box).
document.addEventListener('submit', function (e) {
  var form = e.target.closest('[data-confirm]');
  if (!form || form.dataset.confirmed) return;
  e.preventDefault();
  var dialog = document.getElementById('confirm-dialog');
  if (!dialog) {
    dialog = document.createElement('dialog');
    dialog.id = 'confirm-dialog';
    dialog.className = 'confirm';
    dialog.innerHTML =
      '<div class="confirm-icon" aria-hidden="true">!</div>' +
      '<h2>Are you sure?</h2><p class="confirm-text"></p>' +
      '<div class="confirm-actions">' +
      '<button type="button" class="btn btn-outline" data-no>Keep it</button>' +
      '<button type="button" class="btn btn-danger-solid" data-yes>Yes, cancel</button></div>';
    dialog.addEventListener('click', function (ev) { if (ev.target === dialog) dialog.close(); });
    document.body.appendChild(dialog);
  }
  dialog.querySelector('.confirm-text').textContent = form.dataset.confirm;
  dialog.querySelector('[data-no]').onclick = function () { dialog.close(); };
  dialog.querySelector('[data-yes]').onclick = function () {
    dialog.close();
    form.dataset.confirmed = '1';
    form.requestSubmit();
  };
  dialog.showModal();
});

// Messages get a close button and fade out after a few seconds.
document.querySelectorAll('.messages .message').forEach(function (box) {
  var close = document.createElement('button');
  close.type = 'button';
  close.className = 'close';
  close.setAttribute('aria-label', 'Close message');
  close.textContent = '\u00d7';
  close.onclick = function () { box.remove(); };
  box.appendChild(close);
  if (!box.classList.contains('error')) {
    setTimeout(function () { box.classList.add('hide'); setTimeout(function () { box.remove(); }, 450); }, 7000);
  }
});

// Live preview of the ride while the driver fills in the Offer a ride form.
function updateOfferSummary() {
  var from = document.getElementById('id_from_city');
  var summaryFrom = document.getElementById('summary-from');
  if (!from || !summaryFrom) return; // not on the Offer a ride page

  var to = document.getElementById('id_to_city');
  var departure = document.getElementById('id_departure');
  var price = document.getElementById('id_price_per_seat');
  var seats = document.getElementById('id_total_seats');

  var fromValue = (from.value || '').trim();
  var toValue = to ? (to.value || '').trim() : '';
  var seatsNumber = Number(seats && seats.value) || 0;
  var priceNumber = Number(price && price.value) || 0;

  document.getElementById('summary-from').textContent = fromValue || 'From';
  document.getElementById('summary-to').textContent = toValue || 'To';
  document.getElementById('summary-earn').textContent =
    Math.round(seatsNumber * priceNumber) + ' сом';
  document.getElementById('summary-note').textContent = seatsNumber
    ? 'if all ' + seatsNumber + ' seats are booked. Passengers booking 3+ seats get 10% off.'
    : 'if all seats are booked. Passengers booking 3+ seats get 10% off.';

  var timeLabel = '--:--';
  var dateLabel = 'Choose a date and time.';
  if (departure && departure.value) {
    var when = new Date(departure.value);
    if (!isNaN(when.getTime())) {
      timeLabel = when.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
      dateLabel = when.toLocaleDateString('en-GB', {
        weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
      });
    }
  }
  document.getElementById('summary-time').textContent = timeLabel;
  document.getElementById('summary-date').textContent = dateLabel;
}

document.addEventListener('input', function (e) {
  if (e.target.closest('.offer')) updateOfferSummary();
});

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', updateOfferSummary);
} else {
  updateOfferSummary();
}

// Bottom-right popup notifications (flash messages + unread in-app notifications).
(function () {
  var stack = document.getElementById('toast-stack');
  if (!stack) return;

  var csrfToken = stack.dataset.csrfToken || '';
  var readTemplate = stack.dataset.readUrlTemplate || '';
  var unreadUrl = stack.dataset.unreadUrl || '';

  function markNotificationRead(id) {
    if (!id || !readTemplate) return;
    var url = readTemplate.replace(/0(?=\/read\/?$)/, String(id));
    fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'X-CSRFToken': csrfToken,
        'X-Requested-With': 'XMLHttpRequest',
      },
    }).catch(function () {});
  }

  function dismissToast(toast) {
    if (!toast || toast.dataset.dismissed === '1') return;
    toast.dataset.dismissed = '1';
    var noteId = toast.dataset.notificationId;
    if (noteId) markNotificationRead(noteId);
    toast.remove();
  }

  function scheduleDismiss(toast) {
    window.setTimeout(function () {
      dismissToast(toast);
    }, 10000);
  }

  stack.querySelectorAll('.toast').forEach(scheduleDismiss);

  document.addEventListener('click', function (event) {
    var button = event.target.closest('[data-toast-close]');
    if (!button) return;
    dismissToast(button.closest('.toast'));
  });

  function addNotificationToast(note) {
    if (!note || stack.querySelector('[data-notification-id="' + note.id + '"]')) return;

    var toast = document.createElement('div');
    toast.className = 'toast toast-' + (note.kind || 'info');
    toast.setAttribute('role', 'alert');
    toast.dataset.notificationId = String(note.id);

    var body = document.createElement('div');
    body.className = 'toast-body';
    var title = document.createElement('strong');
    title.textContent = note.subject || 'Notification';
    var message = document.createElement('span');
    message.textContent = note.message || '';
    body.appendChild(title);
    body.appendChild(message);

    var close = document.createElement('button');
    close.type = 'button';
    close.className = 'toast-close';
    close.dataset.toastClose = '';
    close.setAttribute('aria-label', 'Dismiss');
    close.innerHTML = '&times;';

    toast.appendChild(body);
    toast.appendChild(close);
    stack.appendChild(toast);
    scheduleDismiss(toast);
  }

  // Poll so a passenger already on the site sees a cancellation popup without reloading.
  if (unreadUrl && document.querySelector('.auth .who')) {
    window.setInterval(function () {
      fetch(unreadUrl, {
        credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
      })
        .then(function (response) {
          return response.ok ? response.json() : null;
        })
        .then(function (data) {
          if (!data || !data.notifications) return;
          data.notifications.forEach(addNotificationToast);
        })
        .catch(function () {});
    }, 15000);
  }
})();
