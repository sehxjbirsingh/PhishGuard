/**
 * PhishGuard Front-end Client Engine
 * Handles table filtering, email inspection modal, and background Gmail Auto-Sync.
 */

let currentFilter = 'all';

function setFilter(filterType, element) {
  currentFilter = filterType;
  document.querySelectorAll('#filter-pills .filter-pill').forEach(pill => {
    pill.classList.remove('active');
  });
  if (element) element.classList.add('active');
  filterMessages();
}

function clearSearch() {
  const searchInput = document.getElementById('table-search');
  if (searchInput) {
    searchInput.value = '';
    filterMessages();
  }
}

function resetFilters() {
  clearSearch();
  const allPill = document.querySelector('[data-filter="all"]');
  if (allPill) setFilter('all', allPill);
}

function filterMessages() {
  const searchInput = document.getElementById('table-search');
  const clearBtn = document.getElementById('search-clear-btn');
  const query = (searchInput?.value || '').toLowerCase().trim();

  if (clearBtn) {
    if (query.length > 0) clearBtn.classList.remove('hidden');
    else clearBtn.classList.add('hidden');
  }

  const rows = document.querySelectorAll('#messages-tbody tr.message-row');
  let matchCount = 0;

  rows.forEach(row => {
    const status = row.getAttribute('data-status') || '';
    const sender = row.getAttribute('data-sender') || '';
    const subject = row.getAttribute('data-subject') || '';
    const reason = row.getAttribute('data-reason') || '';

    const matchesStatus = (currentFilter === 'all') || (status === currentFilter);
    const matchesQuery = !query ||
      sender.includes(query) ||
      subject.includes(query) ||
      reason.includes(query);

    if (matchesStatus && matchesQuery) {
      row.style.display = '';
      matchCount++;
    } else {
      row.style.display = 'none';
    }
  });

  const noMatchRow = document.getElementById('no-filter-match-row');
  if (noMatchRow) {
    if (rows.length > 0 && matchCount === 0) {
      noMatchRow.classList.remove('hidden');
    } else {
      noMatchRow.classList.add('hidden');
    }
  }
}

function openDetailModal(id, messageData) {
  const modal = document.getElementById('detail-modal');
  if (!modal) return;

  const scorePct = Math.round(messageData.score * 100);
  document.getElementById('modal-title').textContent = `Email #${id}`;

  const statusBadge = document.getElementById('modal-status-badge');
  if (statusBadge) {
    statusBadge.className = 'badge';
    if (messageData.status === 'quarantined') {
      statusBadge.classList.add('badge-danger');
      statusBadge.textContent = 'Quarantined';
    } else if (messageData.status === 'review') {
      statusBadge.classList.add('badge-warning');
      statusBadge.textContent = 'Needs Review';
    } else {
      statusBadge.classList.add('badge-success');
      statusBadge.textContent = 'Delivered';
    }
  }

  document.getElementById('modal-sender').textContent = messageData.sender;
  document.getElementById('modal-time').textContent = messageData.received_at || 'Just now';

  const scoreEl = document.getElementById('modal-score');
  if (scoreEl) {
    scoreEl.textContent = `${scorePct}% (${messageData.verdict.toUpperCase()})`;
    scoreEl.className = 'meta-value font-bold ' + (scorePct >= 55 ? 'text-danger' : (scorePct >= 35 ? 'text-warning' : 'text-success'));
  }

  const statusEl = document.getElementById('modal-status');
  if (statusEl) {
    statusEl.textContent = messageData.status.toUpperCase();
  }

  document.getElementById('modal-subject').textContent = messageData.subject;
  document.getElementById('modal-body').textContent = messageData.body;

  const reasonsContainer = document.getElementById('modal-reasons');
  if (reasonsContainer) {
    reasonsContainer.innerHTML = '';
    const parts = (messageData.reason || '').split(';');
    parts.forEach(p => {
      const trimmed = p.trim();
      if (trimmed) {
        const pill = document.createElement('span');
        pill.className = 'reason-pill';
        pill.textContent = trimmed;
        reasonsContainer.appendChild(pill);
      }
    });
  }

  const reviewForm = document.getElementById('modal-review-form');
  if (reviewForm) {
    reviewForm.action = `/review/${id}`;
  }

  modal.classList.remove('hidden');
  document.body.style.overflow = 'hidden';
}

function closeDetailModal() {
  const modal = document.getElementById('detail-modal');
  if (modal) {
    modal.classList.add('hidden');
    document.body.style.overflow = '';
  }
}

function closeModalOnBackdrop(event) {
  if (event.target.id === 'detail-modal') {
    closeDetailModal();
  }
}

function copyModalBody() {
  const bodyText = document.getElementById('modal-body')?.textContent || '';
  if (bodyText) {
    navigator.clipboard.writeText(bodyText).then(() => {
      alert('Email content copied to clipboard!');
    }).catch(err => {
      console.error('Copy failed:', err);
    });
  }
}

document.addEventListener('DOMContentLoaded', () => {
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeDetailModal();
    }
  });

  setTimeout(() => {
    document.querySelectorAll('.alert').forEach(alert => {
      alert.style.transition = 'opacity 0.4s ease';
      alert.style.opacity = '0';
      setTimeout(() => alert.remove(), 400);
    });
  }, 6000);

  initAutoSync();
});

function initAutoSync() {
  const syncStatusEl = document.getElementById('auto-sync-status-time');

  setInterval(async () => {
    try {
      const res = await fetch('/api/auto-sync');
      if (!res.ok) return;
      const data = await res.json();

      if (data.status === 'success') {
        const timeStr = data.timestamp || new Date().toLocaleTimeString();
        if (syncStatusEl) {
          syncStatusEl.textContent = `(Synced at ${timeStr})`;
        }

        if (data.new_emails_count > 0) {
          const banner = document.createElement('div');
          banner.className = 'alert alert-success';
          banner.style.position = 'fixed';
          banner.style.bottom = '24px';
          banner.style.right = '24px';
          banner.style.zIndex = '99999';
          banner.style.maxWidth = '400px';
          banner.style.boxShadow = '0 8px 24px rgba(5, 150, 105, 0.2)';
          banner.innerHTML = `
            <div class="alert-content">
              <span><strong>Auto-Sync:</strong> Screened ${data.new_emails_count} new email(s) (${data.threats_quarantined} quarantined).</span>
            </div>
          `;
          document.body.appendChild(banner);
          setTimeout(() => {
            banner.remove();
            window.location.reload();
          }, 1500);
        }
      }
    } catch (e) {
      // silent retry
    }
  }, 15000);
}
