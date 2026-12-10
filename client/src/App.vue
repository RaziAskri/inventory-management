<template>
  <div class="app-shell" :class="[`mode-${layoutMode}`, { 'wide-collapsed': layoutMode === 'wide' && collapsed }]">
    <aside
      id="primary-sidebar"
      class="sidebar"
      :class="{ open: sidebarOpen, rail: isRail }"
      aria-label="Primary"
    >
      <div class="sidebar-brand">
        <div class="brand-mark" aria-hidden="true">CC</div>
        <div class="brand-text">
          <span class="brand-name">{{ t('nav.companyName') }}</span>
          <span class="brand-subtitle">{{ t('nav.subtitle') }}</span>
        </div>
      </div>

      <nav class="sidebar-nav">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="sidebar-link"
          :class="{ active: isActive(item.to) }"
          :title="t(item.labelKey)"
          :aria-label="t(item.labelKey)"
        >
          <svg
            width="20"
            height="20"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.75"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path v-for="d in item.icon" :key="d" :d="d" />
          </svg>
          <span class="sidebar-link-label">{{ t(item.labelKey) }}</span>
        </router-link>
      </nav>
      <!-- Collapse control: wide pins/unpins the rail, medium overlays the full sidebar -->
      <div v-if="layoutMode !== 'small'" class="sidebar-footer">
        <button
          class="sidebar-collapse"
          type="button"
          :aria-expanded="isExpanded"
          :aria-label="isExpanded ? t('nav.collapseSidebar') : t('nav.expandSidebar')"
          :title="isExpanded ? t('nav.collapseSidebar') : t('nav.expandSidebar')"
          aria-controls="primary-sidebar"
          @click="toggleSidebar"
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path :d="isExpanded ? 'M15 6l-6 6 6 6' : 'M9 6l6 6-6 6'" />
          </svg>
          <span class="sidebar-link-label">{{ isExpanded ? t('nav.collapseSidebar') : t('nav.expandSidebar') }}</span>
        </button>
      </div>
    </aside>
    <div
      v-if="sidebarOpen"
      class="sidebar-backdrop"
      @click="sidebarOpen = false"
    ></div>

    <div class="app-main">
      <header class="topbar">
        <button
          v-if="layoutMode === 'small'"
          class="sidebar-toggle"
          type="button"
          :aria-label="sidebarOpen ? t('nav.collapseSidebar') : t('nav.expandSidebar')"
          aria-controls="primary-sidebar"
          :aria-expanded="sidebarOpen"
          @click="sidebarOpen = !sidebarOpen"
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" aria-hidden="true">
            <path d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>
        <div class="topbar-actions">
          <LanguageSwitcher />
          <ProfileMenu
            @show-profile-details="showProfileDetails = true"
            @show-tasks="showTasks = true"
          />
        </div>
      </header>
      <FilterBar />
      <main class="main-content">
        <router-view />
      </main>
    </div>

    <ProfileDetailsModal
      :is-open="showProfileDetails"
      @close="showProfileDetails = false"
    />

    <TasksModal
      :is-open="showTasks"
      :tasks="tasks"
      @close="showTasks = false"
      @add-task="addTask"
      @delete-task="deleteTask"
      @toggle-task="toggleTask"
    />
  </div>
</template>

<script>
import { ref, onMounted, onUnmounted, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from './api'
import { useAuth } from './composables/useAuth'
import { useI18n } from './composables/useI18n'
import FilterBar from './components/FilterBar.vue'
import ProfileMenu from './components/ProfileMenu.vue'
import ProfileDetailsModal from './components/ProfileDetailsModal.vue'
import TasksModal from './components/TasksModal.vue'
import LanguageSwitcher from './components/LanguageSwitcher.vue'

export default {
  name: 'App',
  components: {
    FilterBar,
    ProfileMenu,
    ProfileDetailsModal,
    TasksModal,
    LanguageSwitcher
  },
  setup() {
    const { currentUser } = useAuth()
    const { t } = useI18n()
    const route = useRoute()
    // Sidebar state.
    // - collapsed: the user's wide-screen preference (rail vs full), persisted
    //   in localStorage like useI18n does for 'app-locale'.
    // - sidebarOpen: transient. In medium mode it means "full sidebar shown as an
    //   overlay"; in small mode it means "drawer open". Never used in wide mode.
    const savedCollapsed = localStorage.getItem('sidebar-collapsed') === 'true'
    const collapsed = ref(savedCollapsed)
    const sidebarOpen = ref(false)

    // Layout mode from two media queries (no resize handler):
    //   wide   >= 1280px : full sidebar, collapsible to a rail by the user
    //   medium 768-1279  : rail by default, overlay when expanded
    //   small  <  768px  : off-canvas drawer opened from the top bar
    const wideQuery = window.matchMedia('(min-width: 1280px)')
    const mediumQuery = window.matchMedia('(min-width: 768px)')
    const computeMode = () => {
      if (wideQuery.matches) return 'wide'
      return mediumQuery.matches ? 'medium' : 'small'
    }
    const layoutMode = ref(computeMode())
    const onModeChange = () => {
      layoutMode.value = computeMode()
      // Transient open state must not leak between modes
      sidebarOpen.value = false
    }

    // Rail = icons only. Wide: user preference. Medium: unless overlaid. Never in small.
    const isRail = computed(() => {
      if (layoutMode.value === 'wide') return collapsed.value
      if (layoutMode.value === 'medium') return !sidebarOpen.value
      return false
    })
    // Whether the sidebar currently shows labels (drives the toggle's aria state)
    const isExpanded = computed(() => !isRail.value)

    const toggleSidebar = () => {
      if (layoutMode.value === 'wide') {
        collapsed.value = !collapsed.value
      } else {
        sidebarOpen.value = !sidebarOpen.value
      }
    }

    watch(collapsed, (value) => {
      localStorage.setItem('sidebar-collapsed', String(value))
    })

    const showProfileDetails = ref(false)
    const showTasks = ref(false)
    const apiTasks = ref([])

    // Merge mock tasks from currentUser with API tasks
    const tasks = computed(() => {
      return [...currentUser.value.tasks, ...apiTasks.value]
    })

    const loadTasks = async () => {
      try {
        apiTasks.value = await api.getTasks()
      } catch (err) {
        console.error('Failed to load tasks:', err)
      }
    }

    const addTask = async (taskData) => {
      try {
        const newTask = await api.createTask(taskData)
        // Add new task to the beginning of the array
        apiTasks.value.unshift(newTask)
      } catch (err) {
        console.error('Failed to add task:', err)
      }
    }

    const deleteTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const isMockTask = currentUser.value.tasks.some(t => t.id === taskId)

        if (isMockTask) {
          // Remove from mock tasks
          const index = currentUser.value.tasks.findIndex(t => t.id === taskId)
          if (index !== -1) {
            currentUser.value.tasks.splice(index, 1)
          }
        } else {
          // Remove from API tasks
          await api.deleteTask(taskId)
          apiTasks.value = apiTasks.value.filter(t => t.id !== taskId)
        }
      } catch (err) {
        console.error('Failed to delete task:', err)
      }
    }

    const toggleTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const mockTask = currentUser.value.tasks.find(t => t.id === taskId)

        if (mockTask) {
          // Toggle mock task status
          mockTask.status = mockTask.status === 'pending' ? 'completed' : 'pending'
        } else {
          // Toggle API task
          const updatedTask = await api.toggleTask(taskId)
          const index = apiTasks.value.findIndex(t => t.id === taskId)
          if (index !== -1) {
            apiTasks.value[index] = updatedTask
          }
        }
      } catch (err) {
        console.error('Failed to toggle task:', err)
      }
    }

    // Same order and destinations as the previous top nav. Icons are
    // stroke path data rendered inside a shared 24x24 SVG.
    const navItems = [
      { to: '/', labelKey: 'nav.overview', icon: ['M4 13h6V4H4z', 'M14 20h6V4h-6z', 'M4 20h6v-3H4z'] },
      { to: '/inventory', labelKey: 'nav.inventory', icon: ['M21 8 12 3 3 8v8l9 5 9-5z', 'M3 8l9 5 9-5M12 13v8'] },
      { to: '/orders', labelKey: 'nav.orders', icon: ['M9 5h6M9 3h6v4H9z', 'M7 5H5v16h14V5h-2', 'M9 12h6M9 16h6'] },
      { to: '/spending', labelKey: 'nav.finance', icon: ['M3 6h18v12H3z', 'M3 10h18', 'M7 15h3'] },
      { to: '/demand', labelKey: 'nav.demandForecast', icon: ['M3 17l6-6 4 4 8-8', 'M15 7h6v6'] },
      { to: '/restocking', labelKey: 'nav.restocking', icon: ['M20 12a8 8 0 0 1-14.5 4.6M4 12A8 8 0 0 1 18.5 7.4', 'M18.5 3v4.4H14M5.5 21v-4.4H10'] },
      { to: '/reports', labelKey: 'nav.reports', icon: ['M6 3h9l4 4v14H6z', 'M14 3v5h5', 'M9 13h7M9 17h7'] }
    ]

    // "/" must match exactly; every other item matches by prefix.
    const isActive = (to) => {
      return to === '/' ? route.path === '/' : route.path.startsWith(to)
    }

    // Close the drawer / medium overlay after navigating.
    watch(() => route.path, () => {
      sidebarOpen.value = false
    })

    const onKeydown = (event) => {
      if (event.key === 'Escape') sidebarOpen.value = false
    }

    onMounted(() => {
      loadTasks()
      window.addEventListener('keydown', onKeydown)
      wideQuery.addEventListener('change', onModeChange)
      mediumQuery.addEventListener('change', onModeChange)
    })

    onUnmounted(() => {
      window.removeEventListener('keydown', onKeydown)
      wideQuery.removeEventListener('change', onModeChange)
      mediumQuery.removeEventListener('change', onModeChange)
    })

    return {
      t,
      navItems,
      isActive,
      sidebarOpen,
      layoutMode,
      isRail,
      isExpanded,
      collapsed,
      toggleSidebar,
      showProfileDetails,
      showTasks,
      tasks,
      addTask,
      deleteTask,
      toggleTask
    }
  }
}
</script>

<style>
:root {
  /* Spacing: 4px base scale */
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-5: 1.25rem;
  --space-6: 1.5rem;
  --space-8: 2rem;
  --space-10: 2.5rem;

  /* Radius and elevation */
  --radius-sm: 6px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04);
  --shadow-md: 0 4px 12px rgba(15, 23, 42, 0.06);

  /* Color */
  --color-bg: #f8fafc;
  --color-surface: #ffffff;
  --color-border: #e2e8f0;
  --color-border-strong: #cbd5e1;
  --color-text: #0f172a;
  --color-text-muted: #64748b;
  --color-text-subtle: #94a3b8;
  --color-accent: #2563eb;
  --color-accent-soft: #eff6ff;
  --color-sidebar-bg: #0f172a;
  --color-sidebar-text: #94a3b8;
  --color-sidebar-hover: #1e293b;
  --color-sidebar-active: #ffffff;

  /* Layout */
  --sidebar-width: 248px;
  --sidebar-width-collapsed: 72px;
  --topbar-height: 60px;
  --content-max-width: 1440px;
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
  background: var(--color-bg);
  color: #1e293b;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* Visible keyboard focus on every interactive element */
a:focus-visible,
button:focus-visible,
select:focus-visible,
input:focus-visible,
textarea:focus-visible,
[tabindex]:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

/* ---------- Layout shell ---------- */

.app-shell {
  min-height: 100vh;
}

.sidebar {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  width: var(--sidebar-width);
  background: var(--color-sidebar-bg);
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  overflow-x: hidden;
  z-index: 200;
  transition: width 0.2s ease, transform 0.2s ease, visibility 0s;
}

/* Rail: icons only */
.sidebar.rail {
  width: var(--sidebar-width-collapsed);
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: var(--topbar-height);
  padding: 0 var(--space-5);
  flex-shrink: 0;
  border-bottom: 1px solid var(--color-sidebar-hover);
}

.brand-mark {
  width: 36px;
  height: 36px;
  border-radius: var(--radius-md);
  background: var(--color-accent);
  color: var(--color-sidebar-active);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.02em;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.brand-name {
  color: var(--color-sidebar-active);
  font-size: 14px;
  font-weight: 700;
  letter-spacing: -0.01em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.brand-subtitle {
  color: var(--color-sidebar-text);
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sidebar.rail .sidebar-brand {
  justify-content: center;
  padding: 0;
}

.sidebar.rail .brand-text {
  display: none;
}

.sidebar-nav {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  padding: var(--space-4) var(--space-3);
}

.sidebar-link {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: 40px;
  padding: 0 var(--space-3);
  border-radius: var(--radius-md);
  color: var(--color-sidebar-text);
  font-size: 14px;
  font-weight: 500;
  text-decoration: none;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.sidebar-link svg {
  flex-shrink: 0;
}

.sidebar-link-label {
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* Rail: centre icons, hide labels visually but keep them for assistive tech */
.sidebar.rail .sidebar-nav {
  padding-left: var(--space-3);
  padding-right: var(--space-3);
}

.sidebar.rail .sidebar-link,
.sidebar.rail .sidebar-collapse {
  justify-content: center;
  padding: 0;
}

.sidebar.rail .sidebar-link-label {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

/* Icon-sized link so the active highlight reads as an icon background */
.sidebar.rail .sidebar-link {
  width: 40px;
  margin: 0 auto;
}

.sidebar-link:hover {
  background: var(--color-sidebar-hover);
  color: var(--color-sidebar-active);
}

.sidebar-link.active {
  background: var(--color-sidebar-hover);
  color: var(--color-sidebar-active);
}

/* 3px accent bar on the left edge of the active item */
.sidebar-link.active::before {
  content: '';
  position: absolute;
  left: 0;
  top: var(--space-2);
  bottom: var(--space-2);
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--color-accent);
}

.sidebar-link:focus-visible {
  outline-color: var(--color-sidebar-active);
  outline-offset: -2px;
}

.sidebar-footer {
  flex-shrink: 0;
  padding: var(--space-3);
  border-top: 1px solid var(--color-sidebar-hover);
}

.sidebar-collapse {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  width: 100%;
  height: 40px;
  padding: 0 var(--space-3);
  background: none;
  border: none;
  border-radius: var(--radius-md);
  color: var(--color-sidebar-text);
  font-family: inherit;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.sidebar-collapse:hover {
  background: var(--color-sidebar-hover);
  color: var(--color-sidebar-active);
}

.sidebar-collapse:focus-visible {
  outline-color: var(--color-sidebar-active);
  outline-offset: -2px;
}

.sidebar-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.5);
  z-index: 190;
}

.app-main {
  margin-left: var(--sidebar-width);
  transition: margin-left 0.2s ease;
  min-height: 100vh;
  /* min-width: 0 lets wide children (tables) scroll inside their own container */
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 100;
  height: var(--topbar-height);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  padding: 0 var(--space-8);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
}

.topbar-actions {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  margin-left: auto;
}

/* Keep the profile button on one line */
.topbar-actions .profile-button,
.topbar-actions .language-button {
  white-space: nowrap;
}

.sidebar-toggle {
  display: none;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  color: var(--color-text);
  cursor: pointer;
}

.sidebar-toggle:hover {
  background: var(--color-bg);
  border-color: var(--color-border-strong);
}

.main-content {
  flex: 1;
  width: 100%;
  max-width: var(--content-max-width);
  margin: 0 auto;
  padding: var(--space-8);
}

/* Content offset follows the layout mode. In medium mode the expanded sidebar
   overlays the content, so the offset stays at the rail width. */
.mode-wide.wide-collapsed .app-main {
  margin-left: var(--sidebar-width-collapsed);
}

.mode-medium .app-main {
  margin-left: var(--sidebar-width-collapsed);
}

.mode-small .app-main {
  margin-left: 0;
}

/* Small: off-canvas drawer */
.mode-small .sidebar {
  transform: translateX(-100%);
  visibility: hidden;
  transition: transform 0.2s ease, visibility 0s linear 0.2s;
}

.mode-small .sidebar.open {
  transform: translateX(0);
  visibility: visible;
  transition: transform 0.2s ease;
  box-shadow: var(--shadow-md);
}

/* Medium: the overlaid full sidebar floats above the content */
.mode-medium .sidebar.open {
  box-shadow: var(--shadow-md);
}

.mode-small .sidebar-toggle {
  display: inline-flex;
}

@media (max-width: 1023px) {
  .topbar {
    padding: 0 var(--space-4);
  }

  .main-content {
    padding: var(--space-4);
  }
}

@media (prefers-reduced-motion: reduce) {
  .sidebar,
  .app-main,
  .mode-small .sidebar,
  .mode-small .sidebar.open {
    transition: none;
  }
}

/* ---------- Shared components ---------- */

.page-header {
  margin-bottom: var(--space-6);
}

.page-header h2 {
  font-size: 30px;
  font-weight: 700;
  color: var(--color-text);
  margin-bottom: var(--space-1);
  letter-spacing: -0.025em;
  line-height: 1.2;
}

.page-header p {
  color: var(--color-text-muted);
  font-size: 14px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: var(--space-5);
  margin-bottom: var(--space-6);
}

.stat-card {
  background: var(--color-surface);
  padding: var(--space-6);
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-border);
  box-shadow: var(--shadow-sm);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

/* Hover emphasis only for cards that are clickable */
.stat-card.clickable:hover,
.stat-card[role='button']:hover {
  border-color: var(--color-border-strong);
  box-shadow: var(--shadow-md);
}

.stat-label {
  color: var(--color-text-muted);
  font-size: 12px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: var(--space-2);
}

.stat-value {
  font-size: 30px;
  font-weight: 700;
  color: var(--color-text);
  letter-spacing: -0.025em;
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}

.stat-card.warning .stat-value {
  color: #ea580c;
}

.stat-card.success .stat-value {
  color: #059669;
}

.stat-card.danger .stat-value {
  color: #dc2626;
}

.stat-card.info .stat-value {
  color: var(--color-accent);
}

.card {
  background: var(--color-surface);
  border-radius: var(--radius-lg);
  padding: var(--space-6);
  border: 1px solid var(--color-border);
  box-shadow: var(--shadow-sm);
  margin-bottom: var(--space-5);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: var(--space-4);
  padding-bottom: var(--space-4);
  border-bottom: 1px solid var(--color-border);
}

.card-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--color-text);
  letter-spacing: -0.01em;
}

.table-container {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
}

thead {
  background: var(--color-bg);
  border-top: 1px solid var(--color-border);
  border-bottom: 1px solid var(--color-border);
}

th {
  text-align: left;
  padding: var(--space-3);
  font-weight: 600;
  color: var(--color-text-muted);
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  white-space: nowrap;
}

td {
  padding: var(--space-3);
  border-top: 1px solid #f1f5f9;
  color: #334155;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}

tbody tr {
  transition: background-color 0.15s ease;
}

tbody tr:hover {
  background: var(--color-bg);
}

.badge {
  display: inline-block;
  padding: var(--space-1) var(--space-3);
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
  text-transform: uppercase;
  letter-spacing: 0.025em;
  white-space: nowrap;
}

.badge.success {
  background: #d1fae5;
  color: #065f46;
}

.badge.warning {
  background: #fed7aa;
  color: #92400e;
}

.badge.danger {
  background: #fecaca;
  color: #991b1b;
}

.badge.info {
  background: #dbeafe;
  color: #1e40af;
}

.badge.increasing {
  background: #d1fae5;
  color: #065f46;
}

.badge.decreasing {
  background: #fecaca;
  color: #991b1b;
}

.badge.stable {
  background: #e0e7ff;
  color: #3730a3;
}

.badge.high {
  background: #fecaca;
  color: #991b1b;
}

.badge.medium {
  background: #fed7aa;
  color: #92400e;
}

.badge.low {
  background: #dbeafe;
  color: #1e40af;
}

/* Shared buttons (available for views; existing views are not migrated) */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  height: 36px;
  padding: 0 var(--space-4);
  border-radius: var(--radius-md);
  border: 1px solid transparent;
  font-family: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.btn-primary {
  background: var(--color-accent);
  color: var(--color-surface);
}

.btn-primary:hover:not(:disabled) {
  background: #1d4ed8;
}

.btn-secondary {
  background: var(--color-surface);
  color: var(--color-text);
  border-color: var(--color-border-strong);
}

.btn-secondary:hover:not(:disabled) {
  background: var(--color-bg);
}

.loading {
  text-align: center;
  padding: var(--space-10);
  color: var(--color-text-muted);
  font-size: 14px;
}

.error {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #991b1b;
  padding: var(--space-4);
  border-radius: var(--radius-md);
  margin: var(--space-4) 0;
  font-size: 14px;
}
</style>
