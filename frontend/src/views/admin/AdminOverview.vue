<template>
  <template v-if="data">
    <div class="ad-stats">
      <div v-for="s in stats" :key="s.label" class="ad-stat"><b>{{ s.value }}</b><span>{{ t(s.label) }}</span></div>
    </div>

    <SettingsGroup :title="t('Setup')" :desc="t('What every workspace relies on.')">
      <div v-for="c in checks" :key="c.title" class="srow">
        <div class="lbl"><b>{{ t(c.title) }}</b><span class="hint">{{ t(c.ok ? c.okText : c.todo) }}</span></div>
        <div class="ctl" style="flex-direction:row;align-items:center;gap:10px">
          <span class="chip" :class="c.ok ? 'ok' : c.optional ? 'muted' : 'warn'">{{ c.ok ? t("Ready") : c.optional ? t("Optional") : t("To do") }}</span>
          <RouterLink class="btn out" :to="{ name: c.to }">{{ c.ok ? t("Edit") : t("Set up") }}</RouterLink>
        </div>
      </div>
    </SettingsGroup>

    <SettingsGroup :title="t('Newest workspaces')" :desc="`Showing ${data.workspaces.length} of ${data.stats.workspaces}.`">
      <div class="tbl-wrap" style="border:0;border-radius:0">
        <table class="tbl">
          <thead><tr><th>{{ t("Workspace") }}</th><th>{{ t("Owner") }}</th><th>{{ t("People") }}</th><th>{{ t("Numbers") }}</th><th>{{ t("Created") }}</th></tr></thead>
          <tbody>
            <tr v-for="w in data.workspaces" :key="w.id">
              <td><b>{{ w.name }}</b></td><td>{{ w.owner || "—" }}</td><td>{{ w.users }}</td><td>{{ w.numbers }}</td>
              <td class="muted">{{ ago(w.created_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </SettingsGroup>
  </template>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import SettingsGroup from "../../components/SettingsGroup.vue";
import { get } from "../../api.js";
import { ago, fail } from "../../utils.js";

const data = ref(null);
const stats = computed(() => {
  const s = data.value.stats;
  return [
    { label: "Workspaces", value: s.workspaces }, { label: "People", value: s.users },
    { label: "WhatsApp numbers", value: s.numbers }, { label: "Messages, last 7 days", value: s.messages_7d },
    { label: "Chats needing a person", value: s.needs_you }, { label: "Replies waiting to retry", value: s.retrying },
  ];
});
const checks = computed(() => {
  const c = data.value.checks;
  return [
    { title: "Default model", ok: c.llm, to: "admin-model", okText: "Workspaces can reply without adding their own key.",
      todo: "Each workspace has to add its own API key before its agents can reply." },
    { title: "WhatsApp server", ok: c.evolution, to: "admin-whatsapp", okText: "Workspaces link numbers by scanning a QR code.",
      todo: "Needed for QR-linked numbers. Until then, workspaces can only use the Cloud API or another gateway." },
    { title: "Email", ok: c.email, to: "admin-email", okText: c.verification ? "Confirmation emails are on." : "Ready to send confirmation emails.",
      todo: c.verification_wanted ? "Needed for email confirmation. Until then, new accounts are confirmed automatically." : "Needed to confirm new accounts’ emails." },
    { title: "Sign-up", ok: true, to: "admin-signup",
      okText: !c.registration_open ? "Sign-ups are closed." : c.verification ? "Anyone can create an account, after confirming their email." : "Anyone can create an account." },
  ];
});
onMounted(async () => { try { data.value = await get("/admin/overview"); } catch (e) { fail(e); } });
</script>
