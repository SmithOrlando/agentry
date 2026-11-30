<template>
  <template v-if="ready">
    <SettingsGroup :title="t('Defaults for new chats')" :desc="t('Used when a chat starts on a number that has no defaults of its own.')">
      <SettingsRow :title="t('Default agent')">
        <select v-model="form.default_agent_id" class="select" style="width:260px" :aria-label="t('Default agent')" :disabled="!admin">
          <option :value="null">{{ t("No agent") }}</option>
          <option v-for="a in agents" :key="a.id" :value="a.id">{{ a.name }}</option></select>
      </SettingsRow>
      <SettingsRow :title="t('Default reply mode')" :desc="t('Draft first is safest while you’re testing.')">
        <SegControl v-model="form.default_mode" :label="t('Default reply mode')" style="width:300px" :disabled="!admin"
                    :options="[{ value: 'auto', label: t('Auto') }, { value: 'draft', label: t('Draft first') }, { value: 'off', label: t('Off') }]" />
      </SettingsRow>
      <SettingsRow :title="t('Ignore group chats')" :desc="t('Agents won’t read or reply in WhatsApp groups.')">
        <ToggleSwitch v-model="form.ignore_groups" :label="t('Ignore group chats')" :disabled="!admin" />
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup :title="t('Sending limits')" :desc="t('Protects your numbers from being flagged as spam.')">
      <SettingsRow :title="t('Max messages per minute, per number')" :desc="t('Extra replies are held as drafts.')">
        <input v-model.number="form.max_per_minute" class="input" type="number" min="1" style="width:120px" :aria-label="t('Max per minute')" :disabled="!admin">
      </SettingsRow>
      <SettingsRow :title="t('Reply delay')" :desc="t('Random wait before each automatic reply, in seconds.')">
        <div class="row-c">
          <input v-model.number="form.delay_min" class="input" type="number" min="0" style="width:90px" :aria-label="t('Minimum delay')" :disabled="!admin">
          <span class="muted">–</span>
          <input v-model.number="form.delay_max" class="input" type="number" min="0" style="width:90px" :aria-label="t('Maximum delay')" :disabled="!admin">
        </div>
      </SettingsRow>
      <SettingsRow :title="t('Opt-out keywords')" :desc="t('Customers who send exactly one of these are never messaged by agents again.')" stack>
        <ChipsInput v-model="form.optout_keywords" :label="t('opt-out keywords')" :disabled="!admin" />
      </SettingsRow>
    </SettingsGroup>
  </template>

  <SettingsGroup :title="t('Webhook addresses')" :desc="t('Where each provider must deliver incoming messages.')">
    <template #action><RouterLink class="btn out" :to="{ name: 'whatsapp' }">{{ t("Manage numbers") }}</RouterLink></template>
    <div v-for="c in connections" :key="c.id" class="srow stack">
      <div class="lbl"><b>{{ c.name }}</b><span class="hint">{{ c.provider }}</span></div>
      <div class="ctl" style="flex-direction:row;gap:8px">
        <input class="input" readonly :value="c.webhook_url" :aria-label="t('Webhook URL for {name}', { name: c.name })">
        <button class="btn icon" type="button" :aria-label="t('Copy')" @click="copy(c.webhook_url)"><AppIcon name="copy" size="18" /></button>
      </div>
    </div>
    <div v-if="!connections.length" class="empty small">{{ t("No numbers connected yet.") }}</div>
  </SettingsGroup>
  <SaveBar :dirty="dirty" :saving="saving" @save="save" @discard="discard" />
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import AppIcon from "../../components/AppIcon.vue";
import ChipsInput from "../../components/ChipsInput.vue";
import SaveBar from "../../components/SaveBar.vue";
import SegControl from "../../components/SegControl.vue";
import SettingsGroup from "../../components/SettingsGroup.vue";
import SettingsRow from "../../components/SettingsRow.vue";
import ToggleSwitch from "../../components/ToggleSwitch.vue";
import { useSettingsForm } from "../../composables/useSettingsForm.js";
import { get, patch } from "../../api.js";
import { can } from "../../session.js";
import { copy, fail } from "../../utils.js";

const admin = computed(() => can("admin"));
const agents = ref([]);
const connections = ref([]);
const { form, dirty, saving, save, discard, ready } = useSettingsForm(
  () => get("/settings/whatsapp"),
  (f) => patch("/settings/whatsapp", f),
);

onMounted(async () => {
  try {
    const [a, c] = await Promise.all([get("/agents"), get("/whatsapp/connections")]);
    agents.value = a.agents; connections.value = c.connections;
  } catch (e) { fail(e); }
});
</script>

<style scoped>
.row-c { display: flex; align-items: center; gap: 8px; }
</style>
