/**
 * GyaanSetu Core Interactive JavaScript
 */

document.addEventListener('DOMContentLoaded', () => {
  // Initialize Lucide Icons
  if (window.lucide) {
    window.lucide.createIcons();
  }

  // Setup toast auto-dismiss
  const toasts = document.querySelectorAll('.toast-alert');
  toasts.forEach(toast => {
    setTimeout(() => {
      toast.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(-10px)';
      setTimeout(() => toast.remove(), 400);
    }, 4500);
  });

  // Setup global CSRF token helper
  window.getCsrfToken = () => {
    const cookie = document.cookie
      .split('; ')
      .find(row => row.startsWith('csrftoken='));
    return cookie ? cookie.split('=')[1] : '';
  };

  // Mobile sidebar drawer toggle
  const mobileMenuBtn = document.getElementById('mobile-menu-btn');
  const sidebar = document.getElementById('app-sidebar');
  const sidebarOverlay = document.getElementById('sidebar-overlay');

  if (mobileMenuBtn && sidebar) {
    mobileMenuBtn.addEventListener('click', () => {
      sidebar.classList.toggle('-translate-x-full');
      if (sidebarOverlay) {
        sidebarOverlay.classList.toggle('hidden');
      }
    });
  }

  if (sidebarOverlay && sidebar) {
    sidebarOverlay.addEventListener('click', () => {
      sidebar.classList.add('-translate-x-full');
      sidebarOverlay.classList.add('hidden');
    });
  }

  // Profile dropdown menu toggle
  const profileDropdownBtn = document.getElementById('profile-dropdown-btn');
  const profileDropdownMenu = document.getElementById('profile-dropdown-menu');

  if (profileDropdownBtn && profileDropdownMenu) {
    profileDropdownBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      profileDropdownMenu.classList.toggle('hidden');
    });

    document.addEventListener('click', () => {
      profileDropdownMenu.classList.add('hidden');
    });
  }

  // Notification dropdown toggle
  const notifDropdownBtn = document.getElementById('notif-dropdown-btn');
  const notifDropdownMenu = document.getElementById('notif-dropdown-menu');

  if (notifDropdownBtn && notifDropdownMenu) {
    notifDropdownBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      notifDropdownMenu.classList.toggle('hidden');
    });

    document.addEventListener('click', () => {
      notifDropdownMenu.classList.add('hidden');
    });
  }
});

// Generic confirmation modal helper
function confirmAction(message, onConfirm) {
  if (confirm(message)) {
    onConfirm();
  }
}

// AJAX Voting Handler
async function handleVote(targetType, targetId, voteType = 'upvote') {
  try {
    const response = await fetch(`/academics/vote/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': window.getCsrfToken()
      },
      body: JSON.stringify({
        target_type: targetType,
        target_id: targetId,
        vote_type: voteType
      })
    });
    const data = await response.json();
    if (data.status === 'success') {
      const voteCountEl = document.getElementById(`vote-count-${targetType}-${targetId}`);
      if (voteCountEl) {
        voteCountEl.textContent = data.upvotes_count;
      }
      const voteBtn = document.getElementById(`vote-btn-${targetType}-${targetId}`);
      if (voteBtn) {
        if (data.voted) {
          voteBtn.classList.add('text-teal-600', 'bg-teal-50', 'border-teal-300');
        } else {
          voteBtn.classList.remove('text-teal-600', 'bg-teal-50', 'border-teal-300');
        }
      }
    } else {
      alert(data.message || 'Unable to register vote.');
    }
  } catch (error) {
    console.error('Vote error:', error);
  }
}

// AJAX Bookmark Handler
async function handleBookmark(targetType, targetId) {
  try {
    const response = await fetch(`/academics/bookmark/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': window.getCsrfToken()
      },
      body: JSON.stringify({
        target_type: targetType,
        target_id: targetId
      })
    });
    const data = await response.json();
    if (data.status === 'success') {
      const bookmarkBtn = document.getElementById(`bookmark-btn-${targetType}-${targetId}`);
      if (bookmarkBtn) {
        if (data.bookmarked) {
          bookmarkBtn.classList.add('text-amber-600', 'bg-amber-50');
        } else {
          bookmarkBtn.classList.remove('text-amber-600', 'bg-amber-50');
        }
      }
    } else {
      alert(data.message || 'Unable to update bookmark.');
    }
  } catch (error) {
    console.error('Bookmark error:', error);
  }
}
