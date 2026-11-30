<template>
  <template v-if="ready">
    <SettingsGroup :title="t('Accounts')" :desc="t('Anyone with the link can create a workspace. There’s no limit on how many.')">
      <SettingsRow :title="t('Anyone can create an account')" :desc="t('Turn off to stop new workspaces. Teammates invited to an existing workspace can always join.')">
        <ToggleSwitch v-model="form.allow_registration" :label="t('Anyone can create an account')" />
      </SettingsRow>
      <SettingsRow :title="t('Confirm email before first sign-in')" :desc="t('New accounts get a link by email and can’t sign in until they open it.')">
        <ToggleSwitch v-model="form.require_verification" :label="t('Confirm email before first sign-in')" />
      </SettingsRow>
    </SettingsGroup>
    <p v-if="form.require_verification && !emailReady" class="note warn-note"><AppIcon name="alert" size="18" />
      <span>{{ t("Email isn’t set up yet, so new accounts are confirmed automatically for now.") }}
        <TrText k="{link} to turn confirmation on."><template #link><RouterLink :to="{ name: 'admin-email' }">{{ t("Set up email") }}</RouterLink></template></TrText></span></p>
    <p v-else-if="form.require_verification" class="note"><AppIcon name="check" size="18" />
      <span>{{ t("Confirmation is on. Links work for {hours}; people can ask for a new one from the sign-in page.", { hours: tn(hours, "{n} hours") }) }}</span></p>
  </template>
  <SaveBar platform :dirty="dirty" :saving="saving" @save="save" @discard="discard" />
</template>

<script setup>
import { onMounted, ref } from "vue";
import AppIcon from "../../components/AppIcon.vue";
import SaveBar from "../../components/SaveBar.vue";
import TrText from "../../components/TrText.vue";
import SettingsGroup from "../../components/SettingsGroup.vue";
import SettingsRow from "../../components/SettingsRow.vue";
import ToggleSwitch from "../../components/ToggleSwitch.vue";
import { useAdminSection } from "../../composables/useAdminSection.js";
import { get } from "../../api.js";

const { form, dirty, saving, save, discard, ready } = useAdminSection("signup");
const emailReady = ref(true);
const hours = ref(48);
onMounted(async () => {
  try { const { checks } = await get("/admin/overview"); emailReady.value = checks.email; hours.value = checks.verify_hours; } catch { /* keep defaults */ }
});
</script>

<style scoped>
.warn-note { border-color: color-mix(in srgb, var(--warn) 45%, transparent); }
.warn-note > :deep(svg) { color: var(--warn); flex-shrink: 0; }
</style>
