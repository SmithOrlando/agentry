<template>
  <main class="auth verify">
    <section class="card" aria-live="polite">
      <div class="brand" style="padding:0"><BrandMark /><b>agentry</b></div>
      <template v-if="state === 'working'">
        <h2 class="form-title">{{ t("Confirming your email…") }}</h2>
        <p class="muted">{{ t("One moment.") }}</p>
      </template>
      <template v-else-if="state === 'done'">
        <span class="tile big-tile"><AppIcon name="check" size="26" /></span>
        <h2 class="form-title">{{ t("Email confirmed") }}</h2>
        <p class="muted">{{ t("You’re all set. Taking you to your workspace…") }}</p>
        <RouterLink class="btn pri" to="/">{{ t("Open Agentry") }}</RouterLink>
      </template>
      <template v-else>
        <span class="tile big-tile bad"><AppIcon name="alert" size="26" /></span>
        <h2 class="form-title">{{ expired ? t("This link has expired") : t("This link doesn’t work") }}</h2>
        <p class="muted">{{ message }}</p>
        <p class="muted small">{{ expired ? t("Sign in and we’ll offer to send a new one.") : t("Open the newest email we sent you, or sign in to get a new link.") }}</p>
        <RouterLink class="btn pri" :to="{ name: 'login' }">{{ t("Go to sign in") }}</RouterLink>
      </template>
    </section>
  </main>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import AppIcon from "../components/AppIcon.vue";
import BrandMark from "../components/BrandMark.vue";
import { post } from "../api.js";
import { t } from "../i18n.js";
import { loadSession } from "../session.js";

const route = useRoute();
const router = useRouter();
const state = ref("working");
const message = ref("");
const expired = ref(false);

onMounted(async () => {
  const token = String(route.query.token || "");
  if (!token) { state.value = "error"; message.value = t("The link is missing its code."); return; }
  try {
    await post("/auth/verify", { token });
    await loadSession();
    state.value = "done";
    setTimeout(() => router.push("/"), 1500);
  } catch (e) {
    state.value = "error";
    expired.value = e.data?.code === "expired";
    message.value = e.message;
  }
});
</script>

<style scoped>
.verify { display: grid; place-items: center; min-height: 100vh; padding: 24px; }
.verify .card { width: min(440px, 100%); gap: 16px; }
.form-title { font-size: 26px; }
.big-tile { width: 52px; height: 52px; border-radius: 16px; display: grid; place-items: center; background: var(--mint); color: var(--mint-ink); }
.big-tile.bad { background: var(--err-soft); color: var(--err); }
</style>
