<template>
  <SettingsGroup v-if="admin" :title="t('Invite people')" :desc="inviteDesc">
    <div class="invite-row">
      <label class="search" style="flex:1 1 280px"><AppIcon name="mail" size="18" /><span class="sr">{{ t("Email addresses") }}</span>
        <input v-model="emails" :placeholder="t('name@company.com, another@company.com')"></label>
      <label for="role" class="sr">{{ t("Role") }}</label>
      <select id="role" v-model="role" class="select" style="width:150px">
        <option value="supervisor">{{ t("Supervisor") }}</option><option value="admin">{{ t("Admin") }}</option><option value="viewer">{{ t("Viewer") }}</option></select>
      <button class="btn pri" type="button" :disabled="sending" @click="invite">{{ sending ? t("Sending…") : emailReady ? t("Send invites") : t("Create invites") }}</button>
    </div>
    <div v-if="links.length" class="links" aria-live="polite">
      <div v-for="l in links" :key="l.email" class="link-row">
        <span class="small link-email">{{ l.email }}</span>
        <span v-if="l.error" class="chip err">{{ t("Not invited") }}</span>
        <span v-else-if="l.email_sent" class="chip ok">{{ t("Emailed") }}</span>
        <span v-else class="chip warn">{{ t("Share the link") }}</span>
        <span v-if="l.error" class="muted small link-err">{{ l.error }}</span>
        <template v-else>
          <input class="input" readonly :value="l.link" :aria-label="t('Invite link for {name}', { name: l.email })">
          <button class="btn icon" type="button" :aria-label="t('Copy link for {name}', { name: l.email })" @click="copy(l.link)"><AppIcon name="copy" size="18" /></button>
        </template>
      </div>
    </div>
  </SettingsGroup>

  <SettingsGroup :title="t('Members')" :desc="`${members.length} ${members.length === 1 ? 'person' : 'people'} in this workspace.`">
    <div v-for="m in members" :key="m.id" class="listrow">
      <span class="avatar" :style="{ background: colorFor(m.email) }">{{ initials(m.name) }}</span>
      <div class="who"><b>{{ m.name }} <span v-if="m.id === me" class="chip info">{{ t("You") }}</span></b><span class="muted small">{{ m.email }}</span></div>
      <span class="muted small" style="width:110px">{{ ago(m.last_active_at) }}</span>
      <span v-if="m.role === 'owner' || !admin" class="chip">{{ roleName(m.role) }}</span>
      <template v-else>
        <select class="select" style="width:150px" :value="m.role" :aria-label="t('Role for {name}', { name: m.name })" @change="setRole(m, $event.target.value)">
          <option v-for="r in ['admin', 'supervisor', 'viewer']" :key="r" :value="r">{{ roleName(r) }}</option></select>
        <button v-if="m.id !== me" class="btn link err" type="button" @click="removeMember(m)">{{ t("Remove") }}</button>
      </template>
    </div>
  </SettingsGroup>

  <SettingsGroup :title="t('Pending invites')">
    <div v-for="i in invites" :key="i.id" class="listrow">
      <span class="tile" style="background:var(--hi);color:var(--mut)">?</span>
      <div class="who"><b>{{ i.email }}</b><span class="muted small">{{ roleName(i.role) }} · {{ t("invited {when}", { when: ago(i.created_at) }) }}</span></div>
      <span v-if="i.expired" class="chip err">{{ t("Expired") }}</span>
      <span v-else class="chip muted">{{ expiresIn(i.expires_at) }}</span>
      <template v-if="admin">
        <button class="btn out" type="button" @click="resend(i)">{{ i.expired ? t("Send a new link") : t("Resend") }}</button>
        <button class="btn link err" type="button" @click="revoke(i)">{{ t("Revoke") }}</button>
      </template>
    </div>
    <div v-if="!invites.length" class="empty small">{{ t("No pending invites.") }}</div>
  </SettingsGroup>

  <SettingsGroup :title="t('What each role can do')">
    <div class="grid2" style="padding:16px">
      <div v-for="r in ROLES" :key="r[0]" class="card role-card"><b>{{ roleName(r[0].toLowerCase()) }}</b><span class="muted small">{{ t(r[1]) }}</span></div>
    </div>
  </SettingsGroup>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import AppIcon from "../../components/AppIcon.vue";
import SettingsGroup from "../../components/SettingsGroup.vue";
import { del, get, patch, post } from "../../api.js";
import { can } from "../../session.js";
import { roleName, t, tn } from "../../i18n.js";
import { ask, ago, colorFor, copy, fail, initials, toast } from "../../utils.js";


const ROLES = [["Owner", "Everything, including deleting the workspace."], ["Admin", "Manage agents, numbers, API keys, settings and team."],
  ["Supervisor", "Work the inbox, approve drafts, upload knowledge, use the Playground."], ["Viewer", "Read chats, files and settings only."]];
const admin = computed(() => can("admin"));
const members = ref([]);
const invites = ref([]);
const me = ref(null);
const emails = ref("");
const role = ref("supervisor");
const links = ref([]);
const emailReady = ref(false);
const inviteDays = ref(7);
const sending = ref(false);
const inviteDesc = computed(() => (emailReady.value
  ? t("We email each person a link that works for {days}. The link is also shown here if you want to share it yourself.", { days: tn(inviteDays.value, "{n} days") })
  : t("Email isn’t set up on this server, so share the link that appears below. It works for {days}.", { days: tn(inviteDays.value, "{n} days") })));

function expiresIn(at) {
  const days = Math.ceil((new Date(at) - Date.now()) / 86400000);
  return days <= 1 ? t("Expires today") : tn(days, "Expires in {n} days");
}

async function load() {
  try {
    const r = await get("/team");
    members.value = r.members; invites.value = r.invites; me.value = r.me;
    emailReady.value = r.email_ready; inviteDays.value = r.invite_days;
  } catch (e) { fail(e); }
}
async function invite() {
  sending.value = true;
  try {
    links.value = (await post("/team/invites", { emails: emails.value, role: role.value })).invites;
    const emailed = links.value.filter((l) => l.email_sent).length;
    if (emailed) toast(tn(emailed, "{n} invites emailed"));
    emails.value = ""; load();
  } catch (e) { fail(e); }
  sending.value = false;
}
async function resend(i) {
  try {
    const r = await post(`/team/invites/${i.id}/resend`);
    links.value = [r];
    toast(r.email_sent ? t("New link emailed to {email}", { email: r.email }) : t("New link created. Share it below."));
    load();
  } catch (e) { fail(e); }
}
async function setRole(m, r) {
  try { await patch(`/team/members/${m.id}`, { role: r }); toast("Role updated"); load(); } catch (e) { fail(e); }
}
async function removeMember(m) {
  if (!(await ask(t("Remove {name} from the workspace?", { name: m.name }), { ok: "Remove", danger: true }))) return;
  try { await del(`/team/members/${m.id}`); load(); } catch (e) { fail(e); }
}
async function revoke(i) {
  try { await del(`/team/invites/${i.id}`); load(); } catch (e) { fail(e); }
}
onMounted(load);
</script>

<style scoped>
.invite-row { display: flex; flex-wrap: wrap; gap: 10px; padding: 16px 20px; }
.links { padding: 0 20px 16px; display: flex; flex-direction: column; gap: 8px; }
.link-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.link-row .input { flex: 1 1 240px; }
.link-email { width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.link-err { flex: 1 1 240px; }
.row-c { display: flex; align-items: center; gap: 8px; }
.role-card { padding: 14px; gap: 4px; background: var(--panel); }
</style>
