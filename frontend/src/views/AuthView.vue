<template>
  <main class="auth lab">
    <div class="dots" aria-hidden="true"></div>
    <label class="lang-switch"><AppIcon name="globe" size="16" /><span class="sr">{{ t("Language") }}</span>
      <select :value="i18n.locale" @change="setLocale($event.target.value)">
        <option v-for="l in LANGUAGES" :key="l.code" :value="l.code">{{ l.name }}</option></select></label>
    <section class="intro">
      <span class="kind"><span class="live-dot"></span>{{ t("A project from the AI Wonder Lab") }}</span>
      <h1 class="big">{{ t("AI agents that answer your WhatsApp chats.") }}</h1>
      <p class="muted">{{ t("Teach them with your own files, choose the model, and decide when they reply on their own and when they wait for you.") }}</p>
    </section>
    <!-- After sign-up (or signing in unconfirmed) when email confirmation is on -->
    <section v-if="pending" class="card" aria-live="polite">
      <div class="brand" style="padding:0"><BrandMark /><b>agentry</b></div>
      <span class="tile big-tile"><AppIcon name="mail" size="26" /></span>
      <div>
        <h2 class="form-title">{{ t("Check your inbox") }}</h2>
        <p class="muted" style="margin-top:6px"><TrText k="We sent a confirmation link to {email}. Open it to finish creating your account."><template #email><b class="addr">{{ pending.email }}</b></template></TrText></p>
      </div>
      <p v-if="pending.sendFailed" class="note"><AppIcon name="alert" size="18" />
        <span>{{ t("The email couldn’t be sent just now. Try again in a minute, or ask the platform admin to check the email settings.") }}</span></p>
      <p class="muted small">{{ t("No email after a few minutes? Check your spam or junk folder (on 163 and QQ mail: 垃圾邮件), or send it again.") }}</p>
      <p v-if="pending.resends >= 2" class="note"><AppIcon name="alert" size="18" />
        <span>{{ t("Still nothing? Some mail providers block messages from new senders. Ask the platform admin to confirm your email for you, or sign up with a different address.") }}</span></p>
      <button class="btn pri" type="button" :disabled="busy || cooldown > 0" @click="resend">
        {{ cooldown > 0 ? t("Send again in {n}s", { n: cooldown }) : t("Send the link again") }}</button>
      <button class="btn out" type="button" @click="pending = null">{{ t("Back to sign in") }}</button>
    </section>
    <form v-else class="card" novalidate @submit.prevent="submit">
      <div class="brand" style="padding:0"><BrandMark /><b>agentry</b></div>
      <div>
        <h2 class="form-title">{{ heading }}</h2>
        <p class="muted" style="margin-top:6px">{{ isLogin ? t("Sign in to manage your agents.") : t("Create your workspace in a minute.") }}</p>
      </div>
      <template v-if="!isLogin">
        <div class="field"><label for="name">{{ t("Your name") }}</label><input id="name" v-model="form.name" class="input" autocomplete="name"></div>
        <div v-if="!invite" class="field"><label for="workspace">{{ t("Business name") }}</label>
          <input id="workspace" v-model="form.workspace" class="input" :placeholder="t('Your business name')"></div>
      </template>
      <div class="field"><label for="email">{{ t("Email") }}</label><input id="email" v-model="form.email" class="input" type="email" autocomplete="email" required></div>
      <div class="field">
        <label for="password">{{ t("Password") }}</label>
        <input id="password" v-model="form.password" class="input" type="password" required minlength="8"
               :autocomplete="isLogin ? 'current-password' : 'new-password'">
        <span v-if="!isLogin" class="hint">{{ t("At least 8 characters.") }}</span>
      </div>
      <div v-if="!isLogin" class="field">
        <label for="password2">{{ t("Confirm password") }}</label>
        <input id="password2" v-model="form.password2" class="input" type="password" required autocomplete="new-password"
               :aria-invalid="mismatch" aria-describedby="password2-hint">
        <span id="password2-hint" class="hint" :class="{ bad: mismatch }" aria-live="polite">{{ mismatch ? t("The passwords don’t match.") : t("Type it again to be sure.") }}</span>
      </div>
      <button class="btn pri" type="submit" :disabled="busy">{{ isLogin ? t("Sign in") : t("Create account") }}</button>
      <p class="muted small" style="text-align:center">
        <template v-if="isLogin">{{ t("New here?") }} <RouterLink :to="{ name: 'register' }">{{ t("Create a workspace") }}</RouterLink></template>
        <template v-else>{{ t("Already have an account?") }} <RouterLink :to="{ name: 'login' }">{{ t("Sign in") }}</RouterLink></template>
      </p>
    </form>
  </main>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import AppIcon from "../components/AppIcon.vue";
import BrandMark from "../components/BrandMark.vue";
import TrText from "../components/TrText.vue";
import { post } from "../api.js";
import { LANGUAGES, i18n, setLocale, t } from "../i18n.js";
import { loadSession } from "../session.js";
import { fail, toast } from "../utils.js";

const props = defineProps({ mode: { type: String, default: "login" } });
const route = useRoute();
const router = useRouter();
const isLogin = computed(() => props.mode === "login");
const invite = computed(() => route.query.invite || "");
const heading = computed(() => t(isLogin.value ? "Welcome back" : invite.value ? "Join your team" : "Create your workspace"));
const form = reactive({ name: "", workspace: "", email: "", password: "", password2: "" });
// Only flag a mismatch once they've started typing the second password.
const mismatch = computed(() => !isLogin.value && !!form.password2 && form.password2 !== form.password);
const busy = ref(false);
const pending = ref(null);      // {email, sendFailed}: waiting for the user to confirm their email
const cooldown = ref(0);
let cooldownTimer = null;

function startCooldown(seconds = 60) {
  cooldown.value = seconds;
  clearInterval(cooldownTimer);
  cooldownTimer = setInterval(() => { cooldown.value -= 1; if (cooldown.value <= 0) clearInterval(cooldownTimer); }, 1000);
}

async function submit() {
  if (!isLogin.value && form.password !== form.password2) {
    fail(new Error(t(form.password2 ? "The passwords don’t match." : "Confirm your password.")));
    document.getElementById("password2")?.focus();
    return;
  }
  busy.value = true;
  try {
    if (isLogin.value) await post("/auth/login", { email: form.email, password: form.password });
    else {
      const { password2, ...fields } = form;   // the confirmation stays in the browser
      const r = await post("/auth/register", { ...fields, language: i18n.locale, invite_token: invite.value || undefined });
      if (r.verify_required) {
        pending.value = { email: r.email, sendFailed: !r.email_sent, resends: 0 };
        startCooldown();
        busy.value = false;
        return;
      }
    }
    await loadSession();
    router.push(route.query.next || "/");
  } catch (e) {
    if (e.data?.code === "email_unverified") { pending.value = { email: e.data.email, sendFailed: false, resends: 0 }; cooldown.value = 0; }
    else fail(e);
  }
  busy.value = false;
}

async function resend() {
  busy.value = true;
  try {
    await post("/auth/resend", { email: pending.value.email });
    pending.value.sendFailed = false;
    pending.value.resends += 1;
    toast("Sent. Check your inbox.");
    startCooldown();
  } catch (e) { fail(e); if (e.status === 429) startCooldown(); }
  busy.value = false;
}
</script>

<style scoped>
.lab { position: relative; overflow: hidden; display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 48px 72px; padding: 48px max(5vw, 20px); }
/* a quiet field of dots: a nod to the lab's point cloud */
.dots { position: absolute; inset: -10%; pointer-events: none;
  background-image: radial-gradient(circle, color-mix(in srgb, var(--tx) 30%, transparent) 1.2px, transparent 1.6px);
  background-size: 22px 22px;
  mask-image: radial-gradient(ellipse 55% 60% at 70% 45%, #000 0%, transparent 70%);
  -webkit-mask-image: radial-gradient(ellipse 55% 60% at 70% 45%, #000 0%, transparent 70%);
  animation: drift 60s linear infinite; }
@keyframes drift { to { transform: translate(22px, 22px); } }
.intro { position: relative; flex: 1 1 380px; max-width: 520px; display: flex; flex-direction: column; gap: 18px; }
.kind { display: inline-flex; align-items: center; gap: 10px; font-size: 14px; font-weight: 500; color: var(--mut); }
.big { font-size: clamp(36px, 4.6vw, 56px); line-height: 1.02; letter-spacing: -0.025em; }
.intro p { font-size: 17px; max-width: 44ch; line-height: 1.55; }
.card { position: relative; }
.form-title { font-size: 26px; }
.big-tile { width: 52px; height: 52px; border-radius: 16px; display: grid; place-items: center; background: var(--mint); color: var(--mint-ink); }
.addr { word-break: break-all; color: var(--tx); }
.hint.bad { color: var(--err); font-weight: 600; }
</style>
