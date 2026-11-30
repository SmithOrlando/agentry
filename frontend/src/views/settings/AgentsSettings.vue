<template>
  <SettingsGroup :title="t('Your agents')" :desc="t('Each agent has its own instructions, knowledge files and (optionally) model.')">
    <template #action><button v-if="admin" class="btn pri" type="button" @click="openEditor(null)"><AppIcon name="plus" size="18" />{{ t("Create agent") }}</button></template>
    <div v-for="a in agents" :key="a.id" class="listrow">
      <span class="tile agent-tile" :style="{ background: a.color }">{{ a.name[0] }}</span>
      <div class="who"><b style="font-size:15px">{{ a.name }}</b>
        <span class="muted small">{{ [a.description, tn(a.file_count, "{n} files"), tn(a.chat_count, "{n} chats"), a.active_model].filter(Boolean).join(" · ") }}</span></div>
      <span class="chip dot" :class="a.active ? 'ok' : 'muted'">{{ a.active ? t("Active") : t("Paused") }}</span>
      <button v-if="admin" class="btn out" type="button" @click="openEditor(a)">{{ t("Edit") }}</button>
    </div>
    <div v-if="loaded && !agents.length" class="empty">{{ t("No agents yet.") }}</div>
  </SettingsGroup>

  <SettingsGroup v-if="ready" :title="t('Defaults for every agent')" :desc="t('Applied to all agents on WhatsApp.')">
    <SettingsRow :title="t('Handoff keywords')" :desc="t('When a customer writes one of these, the chat goes to a human.')" stack>
      <ChipsInput v-model="form.handoff_keywords" :label="t('handoff keywords')" :disabled="!admin" />
    </SettingsRow>
    <SettingsRow :title="t('Never talk about')" :desc="t('Topics agents must decline and hand off.')" stack>
      <ChipsInput v-model="form.never_topics" :label="t('blocked topics')" :disabled="!admin" />
    </SettingsRow>
    <SettingsRow :title="t('Answer general questions')" :desc="t('On: agents also answer everyday questions from general knowledge. Off: they only talk about your business. Business facts always come from your knowledge files.')">
      <ToggleSwitch v-model="form.general_knowledge" :label="t('Answer general questions')" :disabled="!admin" />
    </SettingsRow>
    <SettingsRow :title="t('Sign replies')" :desc="t('Adds the agent’s name at the end of each message.')">
      <ToggleSwitch v-model="form.sign_replies" :label="t('Sign replies')" :disabled="!admin" />
    </SettingsRow>
  </SettingsGroup>
  <SaveBar :dirty="dirty" :saving="saving" @save="save" @discard="discard" />

  <AppDialog v-model:open="editorOpen" :title="editing ? t('Edit {name}', { name: editing.name }) : t('Create agent')">
    <div class="grid2">
      <div class="field"><label for="a-name">{{ t("Name") }}</label><input id="a-name" v-model="draft.name" class="input" required></div>
      <div class="field"><label for="a-color">{{ t("Colour") }}</label><input id="a-color" v-model="draft.color" class="input" type="color" style="padding:4px;height:46px"></div>
    </div>
    <div class="field"><label for="a-desc">{{ t("Short description") }}</label><input id="a-desc" v-model="draft.description" class="input" :placeholder="t('Orders, returns, FAQs')"></div>
    <div v-if="!editing" class="field"><label for="a-tpl">{{ t("Start from template") }}</label>
      <select id="a-tpl" v-model="draft.template" class="select"><option value="">{{ t("Blank") }}</option><option v-for="tpl in templates" :key="tpl" :value="tpl">{{ t(tpl) }}</option></select></div>
    <div class="field"><label for="a-ins">{{ t("Instructions") }}</label><textarea id="a-ins" v-model="draft.instructions" class="textarea" rows="6"></textarea>
      <span class="hint">{{ t("Personality and rules. {business} becomes your workspace name.") }} {{ !editing && draft.template ? t("Leave empty to use the template’s.") : "" }}</span></div>
    <div class="toggle-row"><div><b>{{ t("Active") }}</b><span class="hint">{{ t("Paused agents never reply.") }}</span></div><ToggleSwitch v-model="draft.active" :label="t('Active')" /></div>
    <template #actions>
      <button v-if="editing" class="btn danger" type="button" @click="removeAgent">{{ t("Delete") }}</button><span v-else></span>
      <span class="row-c"><button class="btn out" type="button" @click="editorOpen = false">{{ t("Cancel") }}</button>
        <button class="btn pri" type="button" @click="saveAgent">{{ t("Save") }}</button></span>
    </template>
  </AppDialog>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import AppDialog from "../../components/AppDialog.vue";
import AppIcon from "../../components/AppIcon.vue";
import ChipsInput from "../../components/ChipsInput.vue";
import SaveBar from "../../components/SaveBar.vue";
import SettingsGroup from "../../components/SettingsGroup.vue";
import SettingsRow from "../../components/SettingsRow.vue";
import ToggleSwitch from "../../components/ToggleSwitch.vue";
import { useSettingsForm } from "../../composables/useSettingsForm.js";
import { del, get, patch, post } from "../../api.js";
import { can } from "../../session.js";
import { t } from "../../i18n.js";
import { ask, fail } from "../../utils.js";

const admin = computed(() => can("admin"));
const agents = ref([]);
const templates = ref([]);
const loaded = ref(false);
const editorOpen = ref(false);
const editing = ref(null);
const draft = reactive({ name: "", color: "#11A45F", description: "", instructions: "", active: true, template: "" });

const { form, dirty, saving, save, discard, ready } = useSettingsForm(
  () => get("/settings/agent-defaults"),
  (f) => patch("/settings/agent-defaults", f),
);

async function loadAgents() {
  try { const r = await get("/agents"); agents.value = r.agents; templates.value = r.templates; } catch (e) { fail(e); }
  loaded.value = true;
}

function openEditor(a) {
  editing.value = a;
  Object.assign(draft, { name: a?.name || "", color: a?.color || "#11A45F", description: a?.description || "",
    instructions: a?.instructions || "", active: a ? !!a.active : true, template: "" });
  editorOpen.value = true;
}

async function saveAgent() {
  const body = { name: draft.name, color: draft.color, description: draft.description, instructions: draft.instructions, active: draft.active };
  try {
    if (editing.value) await patch(`/agents/${editing.value.id}`, body);
    else {
      if (draft.template) { body.template = draft.template; if (!body.instructions) delete body.instructions; if (!body.description) delete body.description; }
      await post("/agents", body);
    }
    editorOpen.value = false;
    loadAgents();
  } catch (e) { fail(e); }
}

async function removeAgent() {
  if (!(await ask(t("Delete {name}? Chats it handles become unassigned.", { name: editing.value.name }), { ok: "Delete", danger: true }))) return;
  try { await del(`/agents/${editing.value.id}`); editorOpen.value = false; loadAgents(); } catch (e) { fail(e); }
}

onMounted(loadAgents);
</script>

<style scoped>
.agent-tile { width: 44px; height: 44px; border-radius: 14px; }
.row-c { display: flex; align-items: center; gap: 10px; }
</style>
