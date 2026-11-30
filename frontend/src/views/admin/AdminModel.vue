<template>
  <template v-if="ready">
    <SettingsGroup :title="t('Platform default model')" :desc="t('Workspaces use this until they add their own API key in Settings › Models. Its provider, model and key are never shown to them.')">
      <SettingsRow :title="t('Provider')">
        <select v-model="form.provider" class="select" style="width:260px" :aria-label="t('Provider')">
          <option value="">{{ t("None (every workspace brings its own key)") }}</option>
          <option v-for="p in PROVIDERS" :key="p.id" :value="p.id">{{ p.label }}</option>
        </select>
      </SettingsRow>
      <template v-if="form.provider">
        <SettingsRow :title="t('API key')" :desc="form.api_key_set ? t('A key is saved. Type a new one to replace it.') : t('Stored encrypted. Never shown again after saving.')">
          <div class="ad-row">
            <input v-model="form.api_key" class="input" type="password" autocomplete="off" style="width:260px"
                   :placeholder="form.api_key_set ? t('•••••••• saved') : t('Paste the key')" :aria-label="t('API key')">
            <button v-if="form.api_key_set" class="btn out" type="button" @click="clearKey">{{ t("Remove") }}</button>
          </div>
        </SettingsRow>
        <SettingsRow v-if="form.provider === 'openai_compatible'" :title="t('Base URL')" :desc="t('For OpenRouter, Ollama, vLLM or any OpenAI-style endpoint.')">
          <input v-model="form.base_url" class="input" type="url" style="width:300px" :placeholder="t('https://openrouter.ai/api/v1')" :aria-label="t('Base URL')">
        </SettingsRow>
        <SettingsRow :title="t('Model')" :desc="t('Test the key to choose from the models it can use, or type a model name.')">
          <div class="ad-col">
            <div class="ad-row">
              <input v-model="form.model" class="input" list="admin-models" style="width:260px" :placeholder="STARTER[form.provider] || t('model name')" :aria-label="t('Model')">
              <button class="btn out" type="button" :disabled="testing" @click="test">{{ testing ? t("Testing…") : t("Test key") }}</button>
            </div>
            <datalist id="admin-models"><option v-for="m in models" :key="m" :value="m" /></datalist>
            <span v-if="models.length" class="hint">{{ tn(models.length, "{n} models available with this key.") }}</span>
          </div>
        </SettingsRow>
      </template>
    </SettingsGroup>
    <p class="note"><AppIcon name="shield" size="18" /><span>{{ t("Every reply that uses this model is billed to this key. Workspaces with their own key fall back to it only if they turn on “Fall back to the platform model”.") }}</span></p>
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
import { fail, toast } from "../../utils.js";

const PROVIDERS = [
  { id: "gemini", label: "Google Gemini" }, { id: "openai", label: "OpenAI" }, { id: "anthropic", label: "Anthropic" },
  { id: "deepseek", label: "DeepSeek" }, { id: "qwen", label: "Qwen (Alibaba)" }, { id: "openai_compatible", label: "OpenAI-compatible" },
];
const STARTER = { openai: "gpt-4o-mini", anthropic: "claude-sonnet-4-5", gemini: "gemini-2.5-flash", deepseek: "deepseek-chat", qwen: "qwen-plus" };
const { form, dirty, saving, save, discard, ready } = useAdminSection("llm");
const models = ref([]);
const testing = ref(false);

function clearKey() { form.api_key = ""; form.api_key_clear = true; form.api_key_set = false; }

async function test() {
  testing.value = true;
  try {
    const r = await post("/admin/test/llm", { settings: { ...form } });
    models.value = r.models;
    if (!form.model && r.models.length) form.model = r.models.includes(STARTER[form.provider]) ? STARTER[form.provider] : r.models[0];
    toast("The key works");
  } catch (e) { fail(e); }
  testing.value = false;
}
</script>
