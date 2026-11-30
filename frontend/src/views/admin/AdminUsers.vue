<template>
  <div class="ad-row" style="margin-bottom:14px">
    <label class="search" style="flex:1 1 260px"><AppIcon name="search" size="18" /><span class="sr">Search users</span>
      <input v-model="q" type="search" placeholder="Search name, email or workspace" @input="debouncedLoad"></label>
    <span class="muted small">{{ users.length }} {{ users.length === 1 ? "user" : "users" }}</span>
  </div>
  <div class="tbl-wrap">
    <table class="tbl">
      <thead><tr><th>Person</th><th>Workspace</th><th>Email</th><th>Platform admin</th><th><span class="sr">Actions</span></th></tr></thead>
      <tbody>
        <tr v-for="u in users" :key="u.id">
          <td><b>{{ u.name }}</b><span class="muted small block">{{ u.email }}</span></td>
          <td>{{ u.workspace }}<span class="muted small block">{{ roleLabel(u.role) }}</span></td>
          <td><span class="chip" :class="u.verified ? 'ok' : 'warn'">{{ u.verified ? "Confirmed" : "Not confirmed" }}</span></td>
          <td><ToggleSwitch :model-value="u.is_platform_admin" :label="`Platform admin: ${u.email}`"
                            :disabled="u.id === session.user?.id" @update:model-value="(v) => setAdmin(u, v)" /></td>
          <td class="acts">
            <template v-if="!u.verified">
              <button class="btn out" type="button" @click="resend(u)">Resend link</button>
              <button class="btn out" type="button" @click="markVerified(u)">Mark confirmed</button>
            </template>
          </td>
        </tr>
        <tr v-if="loaded && !users.length"><td colspan="5" class="empty small">No users match.</td></tr>
      </tbody>
    </table>
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import AppIcon from "../../components/AppIcon.vue";
import ToggleSwitch from "../../components/ToggleSwitch.vue";
import { get, patch, post } from "../../api.js";
import { session } from "../../session.js";
import { ask, fail, toast } from "../../utils.js";

const users = ref([]);
const q = ref("");
const loaded = ref(false);
const roleLabel = (r) => (r || "").replace(/^\w/, (c) => c.toUpperCase());

async function load() {
  try { users.value = (await get("/admin/users", { q: q.value })).users; } catch (e) { fail(e); }
  loaded.value = true;
}
let t;
function debouncedLoad() { clearTimeout(t); t = setTimeout(load, 250); }

async function setAdmin(u, value) {
  if (value && !(await ask(`Give ${u.email} access to these admin pages? They’ll be able to change settings for every workspace.`,
    { title: "Make platform admin", ok: "Make admin" }))) return;
  try { await patch(`/admin/users/${u.id}`, { is_platform_admin: value }); u.is_platform_admin = value; toast("Saved"); } catch (e) { fail(e); }
}
async function markVerified(u) {
  try { await patch(`/admin/users/${u.id}`, { verified: true }); u.verified = true; toast(`${u.email} can sign in now`); } catch (e) { fail(e); }
}
async function resend(u) {
  try { await post(`/admin/users/${u.id}/resend`); toast(`Link sent to ${u.email}`); } catch (e) { fail(e); }
}
onMounted(load);
</script>

<style scoped>
.block { display: block; }
.acts { text-align: right; white-space: nowrap; }
.acts .btn + .btn { margin-left: 8px; }
</style>
