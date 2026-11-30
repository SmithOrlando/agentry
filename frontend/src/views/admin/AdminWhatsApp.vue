<template>
  <template v-if="ready">
    <SettingsGroup title="Shared Evolution API server" desc="Every QR-linked WhatsApp number goes through this server. Workspaces can’t use their own: they just name the number and scan the QR code. Without it, QR linking is unavailable.">
      <SettingsRow title="Server URL" desc="The address of your Evolution API, e.g. https://evo.your-domain.com.">
        <input v-model="form.server_url" class="input" type="url" style="width:320px" placeholder="https://evo.your-domain.com" aria-label="Server URL">
      </SettingsRow>
      <SettingsRow title="Global API key" :desc="form.api_key_set ? 'A key is saved. Type a new one to replace it.' : 'AUTHENTICATION_API_KEY from the Evolution server’s .env.'">
        <div class="ad-row">
          <input v-model="form.api_key" class="input" type="password" autocomplete="off" style="width:260px"
                 :placeholder="form.api_key_set ? '•••••••• saved' : 'Paste the key'" aria-label="API key">
          <button v-if="form.api_key_set" class="btn out" type="button" @click="clearKey">Remove</button>
        </div>
      </SettingsRow>
      <SettingsRow title="Check the connection">
        <div class="ad-row">
          <button class="btn out" type="button" :disabled="testing" @click="test">{{ testing ? "Checking…" : "Test connection" }}</button>
          <span v-if="result" class="chip ok">{{ result }}</span>
        </div>
      </SettingsRow>
    </SettingsGroup>
    <p class="note"><AppIcon name="shield" size="18" /><span>Numbers linked this way always use the key saved here, so you can change it later without relinking. Evolution links like WhatsApp Web, which WhatsApp can rate-limit or ban.</span></p>
  </template>
  <SaveBar platform :dirty="dirty" :saving="saving" @save="save" @discard="discard" />
</template>

<script setup>
import { ref } from "vue";
import AppIcon from "../../components/AppIcon.vue";
import SaveBar from "../../components/SaveBar.vue";
import SettingsGroup from "../../components/SettingsGroup.vue";
import SettingsRow from "../../components/SettingsRow.vue";
import { useAdminSection } from "../../composables/useAdminSection.js";
import { post } from "../../api.js";
import { refreshSetup } from "../../session.js";
import { fail } from "../../utils.js";

const { form, dirty, saving, save: saveForm, discard, ready } = useAdminSection("evolution");
const testing = ref(false);
const result = ref("");

async function save() { await saveForm(); refreshSetup(); }
function clearKey() { form.api_key = ""; form.api_key_clear = true; form.api_key_set = false; }

async function test() {
  testing.value = true; result.value = "";
  try {
    const r = await post("/admin/test/evolution", { settings: { ...form } });
    result.value = `Connected · ${r.instances} instance${r.instances === 1 ? "" : "s"}`;
  } catch (e) { fail(e); }
  testing.value = false;
}
</script>
