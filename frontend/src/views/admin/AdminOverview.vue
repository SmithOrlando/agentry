<template>
  <template v-if="data">
    <div class="ad-stats">
      <div v-for="s in stats" :key="s.label" class="ad-stat"><b>{{ s.value }}</b><span>{{ s.label }}</span></div>
    </div>

    <SettingsGroup title="Setup" desc="What every workspace relies on.">
      <div v-for="c in checks" :key="c.title" class="srow">
        <div class="lbl"><b>{{ c.title }}</b><span class="hint">{{ c.ok ? c.okText : c.todo }}</span></div>
        <div class="ctl" style="flex-direction:row;align-items:center;gap:10px">
          <span class="chip" :class="c.ok ? 'ok' : c.optional ? 'muted' : 'warn'">{{ c.ok ? "Ready" : c.optional ? "Optional" : "To do" }}</span>
          <RouterLink class="btn out" :to="{ name: c.to }">{{ c.ok ? "Edit" : "Set up" }}</RouterLink>
        </div>
      </div>
    </SettingsGroup>

    <SettingsGroup title="Newest workspaces" :desc="`Showing ${data.workspaces.length} of ${data.stats.workspaces}.`">
      <div class="tbl-wrap" style="border:0;border-radius:0">
        <table class="tbl">
          <thead><tr><th>Workspace</th><th>Owner</th><th>People</th><th>Numbers</th><th>Created</th></tr></thead>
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
      okText: `${c.registration_open ? "Anyone can create an account" : "Sign-ups are closed"}${c.verification ? ", after confirming their email." : "."}` },
  ];
});
onMounted(async () => { try { data.value = await get("/admin/overview"); } catch (e) { fail(e); } });
</script>
