<script setup lang="ts">
/** Sidebar footer user switcher. OWNED BY FE-SHELL. Props: compact? (avatar only, for the rail). */
import { ChevronsUpDown, Check, UserPlus, Users } from 'lucide-vue-next'
import { useSessionStore } from '@/stores/session'
import Avatar from '@/components/ui/Avatar.vue'
import DropdownMenu, { type MenuEntry } from '@/components/ui/DropdownMenu.vue'

defineProps<{ compact?: boolean }>()
const session = useSessionStore()

const items: MenuEntry[] = [
  { label: 'Manage users', icon: Users, to: { name: 'settings', query: { tab: 'users' } } },
  { label: 'Add a person', icon: UserPlus, to: { name: 'settings', query: { tab: 'users', new: '1' } } },
]

function pick(id: number, close: () => void) {
  close()
  if (id !== session.user?.id) session.switchUser(id)
}
</script>

<template>
  <DropdownMenu :items="items" align="start" placement="top" :width="248" label="Switch user" :sheet-title="null">
    <template #trigger="{ toggle, attrs, open }">
      <button
        class="who"
        :class="{ compact, open }"
        v-bind="attrs"
        :aria-label="`Signed in as ${session.user?.name ?? 'user'} — switch user`"
        :title="compact ? session.user?.name : undefined"
        @click="toggle"
      >
        <Avatar :name="session.user?.name ?? '?'" :color="session.user?.avatar_color" :size="compact ? 32 : 28" />
        <template v-if="!compact">
          <span class="who-text">
            <span class="who-name">{{ session.user?.name ?? 'Guest' }}</span>
            <span class="who-sub">{{ session.users.length > 1 ? `${session.users.length} people` : 'Just you' }}</span>
          </span>
          <ChevronsUpDown class="who-chev" :size="15" />
        </template>
      </button>
    </template>
    <template #header="{ close }">
      <div class="dd-users-title">Switch reader</div>
      <button
        v-for="u in session.users"
        :key="u.id"
        type="button"
        role="menuitem"
        tabindex="-1"
        class="user-row"
        :class="{ current: u.id === session.user?.id }"
        @click="pick(u.id, close)"
      >
        <Avatar :name="u.name" :color="u.avatar_color" :size="26" />
        <span class="user-name">{{ u.name }}</span>
        <Check v-if="u.id === session.user?.id" class="user-check" :size="16" :stroke-width="2.4" />
      </button>
      <div class="dd-sep" role="separator" />
    </template>
  </DropdownMenu>
</template>

<style scoped>
.who {
  display: flex; align-items: center; gap: 10px; width: 100%; min-height: 44px; padding: 6px 8px;
  border: 0; border-radius: var(--radius-md); background: transparent; cursor: pointer; text-align: left;
  transition: background var(--dur-fast) var(--ease);
}
.who:hover, .who.open { background: var(--surface-hover); }
.who.compact { width: 44px; height: 44px; padding: 0; justify-content: center; border-radius: 50%; }
.who-text { flex: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.2; }
.who-name { font-size: var(--fs-sm); font-weight: 600; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.who-sub { font-size: var(--fs-xs); color: var(--text-3); }
.who-chev { color: var(--text-3); flex: none; }

/* menu content (teleported, still scoped) */
.dd-users-title { padding: 8px 10px 4px; font-size: 11px; font-weight: 650; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-3); }
.user-row {
  display: flex; align-items: center; gap: 10px; width: 100%; min-height: 42px; padding: 6px 10px 6px 8px;
  border: 0; border-radius: calc(var(--radius-lg) - 5px); background: transparent; color: var(--text); cursor: pointer; text-align: left;
  font-size: var(--fs-sm); font-weight: 520;
}
.user-row:hover, .user-row:focus-visible { background: var(--surface-hover); box-shadow: none; }
.user-row.current { font-weight: 620; }
.user-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.user-check { color: var(--accent); }
.dd-sep { height: 1px; margin: 5px 6px; background: var(--border); }
</style>
