<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowRightLeft, Check, Info, Plus, RefreshCw, Trash2, UserPlus, Users } from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import Spinner from '@/components/ui/Spinner.vue'
import { api, ApiError } from '@/api/client'
import type { User } from '@/api/types'
import { useSessionStore } from '@/stores/session'
import { useUiStore } from '@/stores/ui'
import { bestTextOn } from '@/theme'
import SettingsCard from './SettingsCard.vue'
import { trackSave } from './save'

const session = useSessionStore()
const ui = useUiStore()

// User avatar colours are user data (stored per user), like collection colours.
const COLORS = ['#e8590c', '#d6336c', '#ae3ec9', '#7048e8', '#4263eb', '#1c7ed6', '#0c8599', '#2b8a3e', '#66a80f', '#f08c00', '#868e96']

const loading = ref(false)
const error = ref<string | null>(null)
const names = ref<Record<number, string>>({})
const colorOpenFor = ref<number | null>(null)
const deleting = ref<User | null>(null)
const busy = ref(false)
const newName = ref('')
const newColor = ref(COLORS[Math.floor(Math.random() * COLORS.length)]!)
const adding = ref(false)

const users = computed(() => session.users)

function syncNames() {
  names.value = Object.fromEntries(users.value.map((u) => [u.id, u.name]))
}

async function load() {
  loading.value = true
  error.value = null
  try {
    await session.refreshUsers()
    syncNames()
  } catch (e) {
    error.value = (e as Error).message || 'Could not load users'
  } finally {
    loading.value = false
  }
}
onMounted(() => {
  syncNames()
  void load()
})

const initials = (n: string) =>
  n
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? '')
    .join('') || '?'

async function rename(u: User) {
  const name = (names.value[u.id] ?? '').trim()
  if (!name || name === u.name) {
    names.value[u.id] = u.name
    return
  }
  try {
    await trackSave(api.users.update(u.id, { name }), conflictMessage)
    await refreshAfterChange(u.id)
  } catch {
    names.value[u.id] = u.name
  }
}

async function setColor(u: User, c: string) {
  colorOpenFor.value = null
  if (c === u.avatar_color) return
  try {
    await trackSave(api.users.update(u.id, { avatar_color: c }))
    await refreshAfterChange(u.id)
  } catch {
    /* toasted */
  }
}

async function refreshAfterChange(id: number) {
  await session.refreshUsers()
  syncNames()
  if (session.user?.id === id) session.user = session.users.find((x) => x.id === id) ?? session.user
}

const conflictMessage = 'That name is already taken, or the server is unreachable.'

async function addUser() {
  const name = newName.value.trim()
  if (!name) return
  adding.value = true
  try {
    const u = await api.users.create({ name, avatar_color: newColor.value })
    await session.refreshUsers()
    syncNames()
    newName.value = ''
    newColor.value = COLORS[Math.floor(Math.random() * COLORS.length)]!
    ui.toast(`Added ${u.name}`, 'success')
  } catch (e) {
    ui.toast(e instanceof ApiError && e.code === 'conflict' ? 'A user with that name already exists' : 'Could not add user', 'error')
  } finally {
    adding.value = false
  }
}

async function confirmDelete() {
  const u = deleting.value
  if (!u) return
  busy.value = true
  try {
    await api.users.remove(u.id)
    deleting.value = null
    ui.toast(`Removed ${u.name}`, 'info')
    if (session.user?.id === u.id) {
      const next = session.users.find((x) => x.id !== u.id)
      if (next) return session.switchUser(next.id)
    }
    await session.refreshUsers()
    syncNames()
  } catch (e) {
    ui.toast((e as Error).message || 'Could not delete user', 'error')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="stack-lg">
    <div class="note">
      <Info :size="16" />
      <span>BloomScroll has no passwords by design — anyone with access to this server can switch profiles. Each person gets their own subscriptions, collections, read state and appearance.</span>
    </div>

    <SettingsCard :icon="Users" title="People" description="Rename, recolour, switch between or remove profiles.">
      <template #actions>
        <button type="button" class="icon-btn" aria-label="Reload users" title="Reload" @click="load"><RefreshCw :size="16" :class="{ spin: loading }" /></button>
      </template>

      <div v-if="loading && !users.length" class="center"><Spinner :size="22" /></div>
      <EmptyState v-else-if="error && !users.length" :icon="Users" title="Couldn’t load users" :message="error">
        <button type="button" class="btn btn-sm" @click="load"><RefreshCw :size="14" /> Try again</button>
      </EmptyState>

      <ul v-else class="users">
        <li v-for="u in users" :key="u.id" class="user" :class="{ me: session.user?.id === u.id }">
          <div class="avatar-wrap">
            <button
              type="button"
              class="avatar"
              :style="{ background: u.avatar_color, color: bestTextOn(u.avatar_color) }"
              :aria-label="`Change colour for ${u.name}`"
              :aria-expanded="colorOpenFor === u.id"
              @click="colorOpenFor = colorOpenFor === u.id ? null : u.id"
            >
              {{ initials(u.name) }}
            </button>
          </div>
          <div class="user-main">
            <input
              v-model="names[u.id]"
              class="name-input"
              :aria-label="`Name for ${u.name}`"
              maxlength="40"
              @keydown.enter="($event.target as HTMLInputElement).blur()"
              @keydown.esc="names[u.id] = u.name; ($event.target as HTMLInputElement).blur()"
              @blur="rename(u)"
            />
            <span class="user-meta">
              <span v-if="session.user?.id === u.id" class="you">You</span>
              Joined {{ new Date(u.created_at).toLocaleDateString(undefined, { month: 'short', year: 'numeric' }) }}
            </span>
            <div v-if="colorOpenFor === u.id" class="palette" role="group" :aria-label="`Colours for ${u.name}`">
              <button
                v-for="c in COLORS"
                :key="c"
                type="button"
                class="pal"
                :style="{ background: c }"
                :aria-label="`Colour ${c}`"
                @click="setColor(u, c)"
              >
                <Check v-if="c === u.avatar_color" :size="14" :stroke-width="3" :color="bestTextOn(c)" />
              </button>
              <label class="pal custom" title="Custom colour">
                <Plus :size="14" />
                <input type="color" class="sr-only" :value="u.avatar_color" @change="setColor(u, ($event.target as HTMLInputElement).value)" />
              </label>
            </div>
          </div>
          <div class="user-actions">
            <button v-if="session.user?.id !== u.id" type="button" class="btn btn-sm" @click="session.switchUser(u.id)">
              <ArrowRightLeft :size="14" /> Switch
            </button>
            <button
              type="button"
              class="icon-btn danger"
              :disabled="users.length <= 1"
              :title="users.length <= 1 ? 'You can’t delete the only user' : `Delete ${u.name}`"
              :aria-label="`Delete ${u.name}`"
              @click="deleting = u"
            >
              <Trash2 :size="16" />
            </button>
          </div>
        </li>
      </ul>
    </SettingsCard>

    <SettingsCard :icon="UserPlus" title="Add a person">
      <form class="add" @submit.prevent="addUser">
        <label class="add-color" :style="{ background: newColor, color: bestTextOn(newColor) }" title="Pick a colour">
          {{ initials(newName || '?') }}
          <input v-model="newColor" type="color" class="sr-only" aria-label="Avatar colour" />
        </label>
        <input v-model="newName" class="input" placeholder="Name" maxlength="40" aria-label="New user name" />
        <button type="submit" class="btn btn-primary" :disabled="!newName.trim() || adding">
          <Spinner v-if="adding" :size="14" /><Plus v-else :size="16" /> Add
        </button>
      </form>
      <div class="quick-colors">
        <button
          v-for="c in COLORS"
          :key="c"
          type="button"
          class="pal sm"
          :style="{ background: c }"
          :aria-label="`Use colour ${c}`"
          @click="newColor = c"
        >
          <Check v-if="c === newColor" :size="12" :stroke-width="3" :color="bestTextOn(c)" />
        </button>
      </div>
    </SettingsCard>

    <BaseModal :open="!!deleting" title="Delete this person?" size="sm" @close="deleting = null">
      <p class="confirm">
        <strong>{{ deleting?.name }}</strong>’s subscriptions, collections, read state and settings will be permanently deleted. This can’t be undone.
      </p>
      <template #footer>
        <button type="button" class="btn btn-ghost" @click="deleting = null">Cancel</button>
        <button type="button" class="btn btn-danger" :disabled="busy" @click="confirmDelete"><Trash2 :size="16" /> Delete</button>
      </template>
    </BaseModal>
  </div>
</template>

<style scoped>
.stack-lg { display: flex; flex-direction: column; gap: var(--space-4); }
.note {
  display: flex;
  gap: var(--space-2);
  padding: var(--space-3) var(--space-4);
  border-radius: var(--radius-md);
  background: var(--surface-2);
  border: 1px dashed var(--border-strong);
  color: var(--text-2);
  font-size: var(--fs-sm);
  line-height: 1.5;
}
.note svg { flex: none; margin-top: 2px; color: var(--text-3); }
.center { display: grid; place-items: center; padding: var(--space-6); }
.users { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; }
.user {
  display: flex;
  align-items: flex-start;
  gap: var(--space-3);
  padding: var(--space-3) 0;
  border-top: 1px solid var(--border);
}
.user:first-child { border-top: none; }
.avatar {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border: none;
  border-radius: 50%;
  font-weight: 700;
  font-size: var(--fs-sm);
  cursor: pointer;
  box-shadow: inset 0 0 0 1px var(--border);
  transition: transform var(--dur-fast) var(--ease);
}
.avatar:hover { transform: scale(1.05); }
.user.me .avatar { box-shadow: 0 0 0 2px var(--surface), 0 0 0 4px var(--accent); }
.user-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.name-input {
  width: 100%;
  min-height: 32px;
  margin-left: -6px;
  padding: 0 6px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  font-weight: 600;
  font-size: var(--fs-md);
  color: var(--text);
}
.name-input:hover { border-color: var(--border); }
.name-input:focus { outline: none; border-color: var(--accent); background: var(--surface); box-shadow: var(--focus-ring); }
.user-meta { display: flex; align-items: center; gap: 6px; font-size: var(--fs-xs); color: var(--text-3); }
.you { padding: 0 7px; border-radius: 99px; background: var(--accent-soft); color: var(--text); font-weight: 650; line-height: 18px; }
.user-actions { display: flex; align-items: center; gap: 4px; flex: none; padding-top: 4px; }
.icon-btn.danger:hover:not(:disabled) { color: var(--danger); }
.icon-btn:disabled { opacity: 0.35; cursor: not-allowed; }
.palette { display: flex; flex-wrap: wrap; gap: 6px; margin-top: var(--space-2); }
.pal {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  padding: 0;
  border: none;
  border-radius: 50%;
  cursor: pointer;
  box-shadow: inset 0 0 0 1px var(--border-strong);
}
.pal.sm { width: 26px; height: 26px; }
.pal.custom { background: var(--surface-2); color: var(--text-2); }
.add { display: flex; align-items: center; gap: var(--space-2); }
.add .input { flex: 1; min-width: 0; }
.add-color {
  display: grid;
  place-items: center;
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  font-weight: 700;
  font-size: var(--fs-sm);
  cursor: pointer;
  position: relative;
}
.add-color:focus-within { box-shadow: var(--focus-ring); }
.quick-colors { display: flex; flex-wrap: wrap; gap: 6px; margin-top: var(--space-3); }
.confirm { margin: 0; color: var(--text-2); line-height: 1.55; }
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
