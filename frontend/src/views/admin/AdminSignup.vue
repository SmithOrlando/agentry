<template>
  <template v-if="ready">
    <SettingsGroup title="Accounts" desc="Anyone with the link can create a workspace. There’s no limit on how many.">
      <SettingsRow title="Anyone can create an account" desc="Turn off to stop new workspaces. Teammates invited to an existing workspace can always join.">
        <ToggleSwitch v-model="form.allow_registration" label="Anyone can create an account" />
      </SettingsRow>
      <SettingsRow title="Confirm email before first sign-in" desc="New accounts get a link by email and can’t sign in until they open it.">
        <ToggleSwitch v-model="form.require_verification" label="Confirm email before first sign-in" />
      </SettingsRow>
    </SettingsGroup>
    <p v-if="form.require_verification && !emailReady" class="note warn-note"><AppIcon name="alert" size="18" />
      <span>Email isn’t set up yet, so new accounts are confirmed automatically for now.
        <RouterLink :to="{ name: 'admin-email' }">Set up email</RouterLink> to turn confirmation on.</span></p>
    <p v-else-if="form.require_verification" class="note"><AppIcon name="check" size="18" />
      <span>Confirmation is on. Links work for {{ hours }} hours; people can ask for a new one from the sign-in page.</span></p>
  </template>
  <SaveBar platform :dirty="dirty" :saving="saving" @save="save" @discard="discard" />
</template>

<script setup>
import { onMounted, ref } from "vue";
import AppIcon from "../../components/AppIcon.vue";
import SaveBar from "../../components/SaveBar.vue";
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
