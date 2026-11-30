<template>
  <main class="main">
    <div class="page">
      <div class="page-head">
        <div><h1>WhatsApp</h1><p>{{ t("Link your business numbers. Every chat on a linked number lands in the Inbox.") }}</p></div>
      </div>

      <div class="wa-grid" :class="{ solo: !can('admin') }">
        <!-- Left: the workspace's numbers -->
        <section class="card nums" aria-labelledby="nums-title">
          <div class="nums-head">
            <h2 id="nums-title">{{ t("Your numbers") }}</h2>
            <span class="muted small">{{ summary }}</span>
          </div>
          <div v-if="loaded && !connections.length" class="nums-empty">
            <span class="tile empty-tile"><AppIcon name="phone" /></span>
            <b>{{ t("No numbers yet") }}</b>
            <span class="muted small">{{ can('admin') ? t("Name your first number on the right, then scan the code with that phone.") : t("An admin of this workspace can link one.") }}</span>
          </div>
          <div v-else class="nums-list">
            <div v-for="c in connections" :key="c.id" class="num-row">
              <span class="tile num-tile" :style="{ background: colorFor(c.name) }"><AppIcon name="phone" /></span>
              <div class="num-text">
                <span class="num-line"><b>{{ c.name }}</b><span class="chip dot" :class="status(c)[1]">{{ status(c)[0] }}</span></span>
                <span class="muted small">{{ [c.phone_number, c.account_name].filter(Boolean).join(" · ") || (c.status === "connected" ? t("Linked") : t("Not linked yet")) }}</span>
                <span class="muted tiny">{{ t(PROVIDER_LABEL[c.provider] || c.provider) }} · {{ t("last message {when}", { when: ago(c.last_message_at) }) }}</span>
              </div>
              <div class="num-acts">
                <button v-if="c.status !== 'connected' && c.provider === 'evolution' && can('admin')" class="btn pri" type="button" @click="showQR(c)">{{ t("Reconnect") }}</button>
                <button v-if="testTools && can('admin')" class="btn out" type="button" @click="openSim(c)">{{ t("Simulate") }}</button>
                <button class="btn icon" type="button" :aria-label="t('Check {name}', { name: c.name })" :title="t('Check status')" @click="refresh(c)"><AppIcon name="refresh" size="18" /></button>
                <button v-if="can('admin')" class="btn icon" type="button" :aria-label="t('Details for {name}', { name: c.name })" :title="t('Details')" @click="info = c"><AppIcon name="more" size="18" /></button>
              </div>
            </div>
          </div>
        </section>

        <!-- Right: link a number (QR). Platform admins also get the other connection methods. -->
        <section v-if="can('admin')" id="add" class="card linker" aria-labelledby="link-title">
          <div class="link-head">
            <span class="tile mint-tile"><AppIcon :name="mode === 'qr' ? 'qr' : 'link'" /></span>
            <div><h2 id="link-title">{{ mode === "qr" ? t("Link a number") : t("Other ways to connect") }}</h2>
              <span class="muted small">{{ mode === "qr" ? t("Scan with the phone you want to link.") : t("Cloud API, gateways and testing. Only platform admins see these.") }}</span></div>
          </div>

          <template v-if="mode === 'qr'">
            <template v-if="!qrFor">
              <p v-if="!evolutionReady" class="note warn-note"><AppIcon name="alert" size="18" />
                <span>{{ t("QR linking isn’t set up on this server yet.") }}
                  <RouterLink v-if="isPlatformAdmin" :to="{ name: 'admin-whatsapp' }">{{ t("Set up the WhatsApp server") }}</RouterLink>
                  <template v-else>{{ t("Ask the platform admin to set up the WhatsApp server.") }}</template></span></p>
              <div class="field"><label for="c-name">{{ t("Name this number") }}</label>
                <input id="c-name" v-model="draft.name" class="input" :placeholder="t('Support line')" @keyup.enter="createQR"></div>
              <button class="btn pri" type="button" :disabled="creating || !evolutionReady" @click="createQR">
                <AppIcon name="qr" size="18" />{{ creating ? t("Preparing the code…") : t("Show QR code") }}</button>
            </template>
            <template v-else>
              <div class="qr-stage">
                <div class="qr">
                  <img v-if="qr" :src="qr" :alt="t('WhatsApp link QR code')">
                  <span v-else><AppIcon name="qr" size="26" /><br>{{ t(qrMessage) }}</span>
                </div>
                <span class="muted small qr-state"><span class="live-dot"></span>{{ t(qrState) }} · {{ qrFor.name }}</span>
              </div>
              <ol class="steps-n"><li>{{ t("Open WhatsApp on the phone") }}</li><li><TrText k="Settings › {item}"><template #item><b>{{ t("Linked devices") }}</b></template></TrText></li><li><TrText k="Tap {button} and scan the code"><template #button><b>{{ t("Link a device") }}</b></template></TrText></li></ol>
              <div class="row-c wrap">
                <button class="btn out" type="button" @click="drawQR"><AppIcon name="refresh" size="18" />{{ t("New code") }}</button>
                <button class="btn out" type="button" @click="closeQR">{{ linked ? t("Link another number") : t("Cancel") }}</button>
              </div>
            </template>
            <p class="note"><AppIcon name="shield" size="18" /><span>{{ t("Links like WhatsApp Web. Keep the phone online now and then, and avoid bulk messages, or WhatsApp may disconnect it.") }}</span></p>
          </template>

          <template v-else>
            <div class="field"><label for="o-name">{{ t("Connection name") }}</label><input id="o-name" v-model="draft.name" class="input" :placeholder="t('Official line')"></div>
            <div role="radiogroup" :aria-label="t('Connection method')" class="col-10">
              <label v-for="p in otherProviders" :key="p.id" class="opt">
                <span class="tile"><AppIcon :name="p.icon" /></span>
                <span class="body">
                  <span class="row-sb"><b>{{ t(p.title) }}</b><span v-if="p.tag" class="chip" :class="p.tagClass">{{ t(p.tag) }}</span></span>
                  <span class="d">{{ t(p.desc) }}</span>
                </span>
                <input v-model="draft.provider" type="radio" name="prov" :value="p.id">
              </label>
            </div>
            <div class="col-12">
              <div v-for="f in fields" :key="f.key" class="field">
                <label :for="`f-${f.key}`">{{ t(f.label) }}</label>
                <input :id="`f-${f.key}`" v-model="draft.config[f.key]" class="input" :type="f.type" :placeholder="f.placeholder">
              </div>
              <span v-if="draft.provider === 'meta_cloud'" class="hint">{{ t("After saving, copy the webhook URL from the number’s details into your Meta app.") }}</span>
            </div>
            <button class="btn pri" type="button" :disabled="creating" @click="createOther">{{ creating ? t("Connecting…") : t("Connect number") }}</button>
          </template>

          <button v-if="isPlatformAdmin" class="linkish" type="button" @click="switchMode">
            {{ mode === "qr" ? t("Other ways to connect (Cloud API, gateway)") : t("← Back to QR code") }}</button>
        </section>
      </div>
    </div>

    <AppDialog v-model:open="simOpen" :title="t('Simulate a customer message')">
      <div class="grid2">
        <div class="field"><label for="s-name">{{ t("Customer name") }}</label><input id="s-name" v-model="sim.name" class="input"></div>
        <div class="field"><label for="s-from">{{ t("Phone") }}</label><input id="s-from" v-model="sim.from" class="input"></div>
      </div>
      <div class="field"><label for="s-text">{{ t("Message") }}</label><textarea id="s-text" v-model="sim.text" class="textarea" rows="3"></textarea></div>
      <template #actions>
        <span></span>
        <span class="row-c"><button class="btn out" type="button" @click="simOpen = false">{{ t("Cancel") }}</button>
          <button class="btn pri" type="button" @click="simulate">{{ t("Send") }}</button></span>
      </template>
    </AppDialog>

    <AppDialog :open="!!info" :title="info?.name" @update:open="(v) => !v && (info = null)">
      <template v-if="info">
        <div class="field">
          <span class="label">{{ t("Webhook URL") }}</span>
          <div class="row-c"><input class="input" readonly :value="info.webhook_url" :aria-label="t('Webhook URL')">
            <button type="button" class="btn icon" :aria-label="t('Copy')" @click="copy(info.webhook_url)"><AppIcon name="copy" size="18" /></button></div>
          <span class="hint">{{ t(HOOK_HINT[info.provider] || "") }}</span>
        </div>
        <p v-if="info.status_detail" class="note">{{ info.status_detail }}</p>
      </template>
      <template #actions>
        <button class="btn danger" type="button" @click="remove(info)">{{ t("Remove number") }}</button>
        <button class="btn pri" type="button" @click="info = null">{{ t("Done") }}</button>
      </template>
    </AppDialog>
  </main>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from "vue";
import AppIcon from "../components/AppIcon.vue";
import AppDialog from "../components/AppDialog.vue";
import TrText from "../components/TrText.vue";
import { del, get, post } from "../api.js";
import { can, session } from "../session.js";
import { t, tn } from "../i18n.js";
import { ask, ago, colorFor, copy, fail, signals, toast } from "../utils.js";

const PROVIDER_LABEL = { evolution: "QR link", meta_cloud: "Cloud API · Meta", generic: "Gateway", sandbox: "Sandbox" };
const STATUS = { connected: ["Live", "ok"], pending: ["Waiting for scan", "warn"], expired: ["Session expired", "err"],
  disconnected: ["Disconnected", "err"], error: ["Error", "err"] };
const status = (c) => { const s = STATUS[c.status]; return s ? [t(s[0]), s[1]] : [c.status, "muted"]; };
const PROVIDERS = [
  { id: "meta_cloud", icon: "shield", title: "WhatsApp Cloud API", tag: "Official", tagClass: "ok", desc: "Meta Business API. Needs a phone number ID, token and app secret." },
  { id: "generic", icon: "link", title: "Other gateway", desc: "WAHA, Z-API, Twilio — any webhook + send API." },
  { id: "sandbox", icon: "bolt", title: "Sandbox (testing)", desc: "No real phone. Simulate customer messages to try your agents." },
];
// Sandbox numbers and Simulate are testing tools: only shown when the server enables them (ENABLE_TEST_TOOLS).
const testTools = computed(() => !!session.setup?.test_tools);
// Customers link numbers by QR only; Cloud API / gateway / sandbox are for the platform admin.
const isPlatformAdmin = computed(() => !!session.user?.is_platform_admin);
const otherProviders = computed(() => PROVIDERS.filter((p) => p.id !== "sandbox" || testTools.value));
const mode = ref("qr");
const linked = ref(false);
// QR (Evolution) numbers always link through the platform admin's server (Admin › WhatsApp server):
// workspaces never enter a server URL or key.
const evolutionReady = computed(() => !!session.setup?.platform_evolution);
const fields = computed(() => FIELDS[draft.provider] || []);
const summary = computed(() => {
  const n = connections.value.length;
  if (!n) return t("None linked yet");
  const live = connections.value.filter((c) => c.status === "connected").length;
  const head = t("{live} of {total} live", { live, total: n });
  return live < n ? `${head} · ${tn(n - live, "{n} need attention")}` : head;
});
const FIELDS = {
  evolution: [],
  meta_cloud: [{ key: "phone_number_id", label: "Phone number ID", type: "text" }, { key: "access_token", label: "Permanent access token", type: "password" },
    { key: "app_secret", label: "App secret", type: "password" }, { key: "verify_token", label: "Webhook verify token (any random text)", type: "text" }],
  generic: [{ key: "send_url", label: "Send URL (we POST {to, text})", placeholder: "https://…", type: "url" },
    { key: "token", label: "Bearer token (optional)", type: "password" }],
  sandbox: [],
};
const HOOK_HINT = {
  meta_cloud: "Paste in Meta › WhatsApp › Configuration as the Callback URL, with your verify token.",
  evolution: "Registered on the platform's WhatsApp server automatically.",
  generic: "Your gateway must POST {from, name, text, id} here.",
  sandbox: "Use Simulate to send test messages.",
};

const connections = ref([]);
const loaded = ref(false);
const draft = reactive({ name: "", provider: "meta_cloud", config: {} });
const creating = ref(false);
const simOpen = ref(false);
const simTarget = ref(null);
const sim = reactive({ name: t("Test customer"), from: "10000000000", text: t("Hi, what are your opening hours?") });
const info = ref(null);
const qrFor = ref(null);
const qr = ref("");
const qrMessage = ref("Generating…");
const qrState = ref("Waiting for scan…");
let qrTimer = null;

watch(() => draft.provider, () => { draft.config = {}; });

async function load() {
  try { connections.value = (await get("/whatsapp/connections")).connections; } catch (e) { fail(e); }
  loaded.value = true;
}

async function refresh(c) {
  try { await post(`/whatsapp/connections/${c.id}/refresh`); await load(); signals.numbers++; } catch (e) { fail(e); }
}

async function createQR() {
  creating.value = true;
  try {
    const { connection } = await post("/whatsapp/connections", { name: draft.name || t("WhatsApp number"), provider: "evolution", config: {} });
    await load();
    signals.numbers++;
    draft.name = "";
    showQR(connection);
  } catch (e) { fail(e); }
  creating.value = false;
}

async function createOther() {
  creating.value = true;
  try {
    const { connection } = await post("/whatsapp/connections", { name: draft.name || t("WhatsApp number"), provider: draft.provider, config: { ...draft.config } });
    toast("Number added");
    await load();
    signals.numbers++;
    if (draft.provider === "meta_cloud") info.value = connection;
    draft.name = ""; draft.config = {};
  } catch (e) { fail(e); }
  creating.value = false;
}

function switchMode() { mode.value = mode.value === "qr" ? "other" : "qr"; draft.name = ""; draft.config = {}; }
function closeQR() { clearInterval(qrTimer); qrFor.value = null; qr.value = ""; linked.value = false; }

async function drawQR() {
  if (!qrFor.value) return;
  qr.value = ""; qrMessage.value = "Generating…";
  try {
    const r = await get(`/whatsapp/connections/${qrFor.value.id}/qr`);
    if (r.qr) qr.value = r.qr; else qrMessage.value = "Already linked";
  } catch (e) { qrMessage.value = e.message; }
}

async function showQR(c) {
  mode.value = "qr";
  linked.value = false;
  qrFor.value = c;
  qrState.value = "Waiting for scan";
  await drawQR();
  document.getElementById("add")?.scrollIntoView({ behavior: "smooth" });
  clearInterval(qrTimer);
  qrTimer = setInterval(async () => {
    try {
      const { connection } = await post(`/whatsapp/connections/${c.id}/refresh`);
      if (connection.status === "connected") {
        clearInterval(qrTimer); qrState.value = "Linked"; linked.value = true; qr.value = ""; qrMessage.value = "Linked! You can close this.";
        toast("Number linked"); load(); signals.numbers++;
      }
    } catch { /* keep polling */ }
  }, 5000);
}

function openSim(c) { simTarget.value = c; simOpen.value = true; }
async function simulate() {
  try {
    await post(`/whatsapp/connections/${simTarget.value.id}/simulate`, { ...sim });
    simOpen.value = false;
    signals.inbox++;
    toast("Message delivered — open the Inbox to see the reply");
  } catch (e) { fail(e); }
}

async function remove(c) {
  const msg = c.provider === "evolution"
    ? t("Remove {name}? All its chats are deleted. The phone is also logged out of this link.", { name: c.name })
    : t("Remove {name}? All its chats are deleted.", { name: c.name });
  if (!(await ask(msg, { title: "Remove number", ok: "Remove", danger: true }))) return;
  try { await del(`/whatsapp/connections/${c.id}`); info.value = null; await load(); signals.numbers++; } catch (e) { fail(e); }
}

onMounted(load);
onUnmounted(() => clearInterval(qrTimer));
</script>

<style scoped>
.wa-grid { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 24px; align-items: start; }
.wa-grid.solo { grid-template-columns: minmax(0, 1fr); }
@media (max-width: 960px) { .wa-grid { grid-template-columns: minmax(0, 1fr); } }
.nums { padding: 0; gap: 0; overflow: hidden; }
.nums-head { display: flex; flex-direction: column; gap: 3px; padding: 20px 20px 16px; }
.nums-list { background: var(--bg); }
.num-row { display: flex; align-items: center; gap: 14px; padding: 16px 20px; border-top: 1px solid var(--bd); }
.num-tile { width: 44px; height: 44px; border-radius: 14px; }
.num-text { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.num-line { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.num-line b { font-size: 15px; }
.tiny { font-size: 12px; }
.num-acts { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.nums-empty { background: var(--bg); border-top: 1px solid var(--bd); padding: 44px 24px; display: flex; flex-direction: column; align-items: center; gap: 8px; text-align: center; }
.nums-empty .muted { max-width: 34ch; }
.empty-tile { width: 52px; height: 52px; border-radius: 16px; background: var(--card); color: var(--mut); }
.link-head { display: flex; align-items: center; gap: 12px; }
.mint-tile { background: var(--mint); color: var(--mint-ink); }
.qr-stage { display: flex; flex-direction: column; align-items: center; gap: 12px; padding: 20px; border-radius: 18px; background: var(--bg); border: 1px solid var(--bd); }
.qr-stage .qr { box-shadow: 0 0 0 1px var(--bd); }
.qr img { width: 100%; height: 100%; object-fit: contain; }
.qr-state { display: inline-flex; align-items: center; gap: 8px; }
.steps-n { margin: 0; padding-left: 20px; line-height: 2; }
.row-sb { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
.row-c { display: flex; align-items: center; gap: 8px; }
.wrap { flex-wrap: wrap; }
.col-10 { display: flex; flex-direction: column; gap: 10px; }
.col-12 { display: flex; flex-direction: column; gap: 12px; }
.warn-note { border-color: color-mix(in srgb, var(--warn) 45%, transparent); }
.warn-note > :deep(svg) { flex-shrink: 0; }
.linkish { all: unset; cursor: pointer; align-self: flex-start; font-size: 13px; font-weight: 600; color: var(--mut); text-decoration: underline; text-underline-offset: 3px; }
.linkish:hover { color: var(--tx); }
.linkish:focus-visible { outline: 2px solid var(--glow); outline-offset: 3px; border-radius: 4px; }
</style>
