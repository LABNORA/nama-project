// Theme boot
if (
  localStorage.getItem("color-theme") === "dark" ||
  (!("color-theme" in localStorage) && window.matchMedia("(prefers-color-scheme: dark)").matches)
) {
  document.documentElement.classList.add("dark");
} else {
  document.documentElement.classList.remove("dark");
}

// Theme toggle (optional per-page)
const themeToggleDarkIcon = document.getElementById("theme-toggle-dark-icon");
const themeToggleLightIcon = document.getElementById("theme-toggle-light-icon");
const themeToggleBtn = document.getElementById("theme-toggle");

if (themeToggleDarkIcon && themeToggleLightIcon && themeToggleBtn) {
  if (
    localStorage.getItem("color-theme") === "dark" ||
    (!("color-theme" in localStorage) && window.matchMedia("(prefers-color-scheme: dark)").matches)
  ) {
    themeToggleLightIcon.classList.remove("hidden");
  } else {
    themeToggleDarkIcon.classList.remove("hidden");
  }

  themeToggleBtn.addEventListener("click", function () {
    themeToggleDarkIcon.classList.toggle("hidden");
    themeToggleLightIcon.classList.toggle("hidden");

    if (localStorage.getItem("color-theme")) {
      if (localStorage.getItem("color-theme") === "light") {
        document.documentElement.classList.add("dark");
        localStorage.setItem("color-theme", "dark");
      } else {
        document.documentElement.classList.remove("dark");
        localStorage.setItem("color-theme", "light");
      }
    } else {
      if (document.documentElement.classList.contains("dark")) {
        document.documentElement.classList.remove("dark");
        localStorage.setItem("color-theme", "light");
      } else {
        document.documentElement.classList.add("dark");
        localStorage.setItem("color-theme", "dark");
      }
    }
  });
}

// Sidebar drawer (mobile)
const sidebar = document.getElementById("nama-sidebar");
const backdrop = document.getElementById("nama-sidebar-backdrop");
const openBtn = document.getElementById("nama-sidebar-open");
const closeBtn = document.getElementById("nama-sidebar-close");

function openSidebar() {
  if (!sidebar || !backdrop) return;
  sidebar.classList.remove("translate-x-full");
  backdrop.classList.remove("hidden");
  document.body.classList.add("overflow-hidden");
}

function closeSidebar() {
  if (!sidebar || !backdrop) return;
  sidebar.classList.add("translate-x-full");
  backdrop.classList.add("hidden");
  document.body.classList.remove("overflow-hidden");
}

if (openBtn) openBtn.addEventListener("click", openSidebar);
if (closeBtn) closeBtn.addEventListener("click", closeSidebar);
if (backdrop) backdrop.addEventListener("click", closeSidebar);

window.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeSidebar();
});
