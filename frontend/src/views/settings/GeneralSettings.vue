<template>
  <template v-if="ready">
    <SettingsGroup :title="t('Workspace')">
      <SettingsRow :title="t('Workspace name')" :desc="t('Used in agent instructions as {business}.')">
        <input v-model="form.name" class="input w280" :aria-label="t('Workspace name')" :disabled="!admin">
      </SettingsRow>
      <SettingsRow :title="t('Default language')" :desc="t('Agents fall back to this when they can’t detect the customer’s.')">
        <select v-model="form.default_language" class="select w260" :aria-label="t('Default language')" :disabled="!admin">
          <option v-for="l in LANGS" :key="l">{{ l }}</option></select>
      </SettingsRow>
      <SettingsRow :title="t('Time zone')" :desc="t('IANA name, used for business hours (e.g. America/Bogota, Asia/Shanghai).')">
        <input v-model="form.timezone" class="input w260" list="tzs" :aria-label="t('Time zone')" :disabled="!admin">
        <datalist id="tzs"><option v-for="z in ZONES" :key="z">{{ z }}</option></datalist>
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup :title="t('Business hours')" :desc="t('Chats with “Business hours only” get the away message outside these times.')">
      <div v-for="[key, label] in DAYS" :key="key" class="srow day-row">
        <div class="lbl" style="flex:0 0 120px"><b>{{ t(label) }}</b></div>
        <div class="day-ctl">
          <ToggleSwitch :model-value="!!form.business_hours[key]" :label="t('{day} open', { day: t(label) })" :disabled="!admin"
                        @update:model-value="(v) => (form.business_hours[key] = v ? ['09:00', '18:00'] : null)" />
          <template v-if="form.business_hours[key]">
            <input v-model="form.business_hours[key][0]" class="input w120" type="time" :aria-label="t('{day} opens', { day: t(label) })" :disabled="!admin"> –
            <input v-model="form.business_hours[key][1]" class="input w120" type="time" :aria-label="t('{day} closes', { day: t(label) })" :disabled="!admin">
          </template>
          <span v-else class="muted">{{ t("Closed") }}</span>
        </div>
      </div>
      <SettingsRow :title="t('Away message')" stack>
        <textarea v-model="form.away_message" class="textarea" rows="3" :aria-label="t('Away message')" :disabled="!admin"></textarea>
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup :title="t('Your preferences')" :desc="t('Only for you. Your teammates pick their own.')">
      <SettingsRow :title="t('Language')" :desc="t('Menus, messages and emails Agentry sends you.')">
        <select class="select w260" :value="i18n.locale" :aria-label="t('Language')" @change="pickLanguage($event.target.value)">
          <option v-for="l in LANGUAGES" :key="l.code" :value="l.code">{{ l.name }}</option></select>
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup :title="t('Appearance')" :desc="t('Stored in this browser.')">
      <SettingsRow :title="t('Theme')">
        <SegControl v-model="theme" :label="t('Theme')" style="width:300px"
                    :options="[{ value: 'system', label: t('System') }, { value: 'light', label: t('Light') }, { value: 'dark', label: t('Dark') }]" />
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup v-if="can('owner')" :title="t('Danger zone')">
      <SettingsRow :title="t('Delete workspace')" :desc="t('Removes all agents, chats, files and connected numbers. This can’t be undone.')">
        <button class="btn danger" type="button" @click="deleteWorkspace">{{ t("Delete workspace") }}</button>
      </SettingsRow>
    </SettingsGroup>
  </template>
  <SaveBar :dirty="dirty" :saving="saving" @save="save" @discard="discard" />
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import SaveBar from "../../components/SaveBar.vue";
import SegControl from "../../components/SegControl.vue";
import SettingsGroup from "../../components/SettingsGroup.vue";
import SettingsRow from "../../components/SettingsRow.vue";
import ToggleSwitch from "../../components/ToggleSwitch.vue";
import { useSettingsForm } from "../../composables/useSettingsForm.js";
import { del, get, patch } from "../../api.js";
import { LANGUAGES, i18n, t } from "../../i18n.js";
import { can, loadSession, setLanguage } from "../../session.js";
import { applyTheme, fail, savedTheme, toast } from "../../utils.js";

const DAYS = [["mon", "Monday"], ["tue", "Tuesday"], ["wed", "Wednesday"], ["thu", "Thursday"], ["fri", "Friday"], ["sat", "Saturday"], ["sun", "Sunday"]];
// Agents' fallback reply language (what they answer customers in), not the interface language.
const LANGS = ["English", "Español", "Português", "中文", "Français", "Русский", "Română"];
const ZONES = ["UTC", "America/Bogota", "America/Mexico_City", "America/Sao_Paulo", "Asia/Shanghai", "Europe/London", "Europe/Madrid"];
const router = useRouter();
const admin = computed(() => can("admin"));
const theme = ref(savedTheme());
watch(theme, applyTheme);

const { form, dirty, saving, save, discard, ready } = useSettingsForm(
  () => get("/settings/general"),
  async (f) => { await patch("/settings/general", f); await loadSession(); },  // refresh the sidebar's workspace name
);

async function pickLanguage(code) {
  try { await setLanguage(code); toast("Language saved"); } catch (e) { fail(e); }
}

async function deleteWorkspace() {
  const c = prompt(t("This deletes everything. Type DELETE to confirm."));
  if (c !== "DELETE") return;
  try { await del("/settings/workspace", { confirm: c }); await loadSession(); router.push({ name: "login" }); } catch (e) { fail(e); }
}
</script>

<style scoped>
.w120 { width: 120px; } .w260 { width: 260px; } .w280 { width: 280px; }
.day-row { padding: 10px 20px; }
.day-ctl { display: flex; align-items: center; gap: 12px; flex: 1; }
</style>
