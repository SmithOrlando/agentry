<template>
  <template v-if="ready">
    <SettingsGroup title="New workspaces" desc="Applies to workspaces created from now on. Existing workspaces keep their agents.">
      <SettingsRow title="Default agent" desc="Answers chats on a new workspace’s numbers until they choose another.">
        <select v-model="form.default_agent" class="select" style="width:260px" aria-label="Default agent">
          <option v-for="a in named" :key="a.name" :value="a.name">{{ a.name }}</option>
        </select>
      </SettingsRow>
      <SettingsRow title="Default reply mode" desc="Draft first lets people review replies before anything is sent.">
        <SegControl v-model="form.default_mode" label="Default reply mode" style="width:300px"
                    :options="[{ value: 'auto', label: 'Auto' }, { value: 'draft', label: 'Draft first' }, { value: 'off', label: 'Off' }]" />
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup title="Starter agents" desc="Each new workspace gets a copy of these. They also appear as templates in Settings › Agents. Use {business} for the workspace’s name.">
      <template #action><button class="btn out" type="button" @click="add"><AppIcon name="plus" size="18" />Add agent</button></template>
      <div v-for="(a, i) in form.starters" :key="i" class="starter">
        <div class="ad-row">
          <input v-model="a.color" type="color" class="swatch" :aria-label="`Colour for ${a.name || 'agent'}`">
          <input v-model="a.name" class="input" style="flex:1 1 180px" placeholder="Agent name" :aria-label="`Name of agent ${i + 1}`">
          <input v-model="a.description" class="input" style="flex:2 1 220px" placeholder="What it handles" :aria-label="`Description of agent ${i + 1}`">
          <button class="btn icon" type="button" :aria-label="`Remove ${a.name || 'agent'}`" :disabled="form.starters.length < 2" @click="remove(i)"><AppIcon name="trash" size="18" /></button>
        </div>
        <textarea v-model="a.instructions" class="textarea" rows="3" :aria-label="`Instructions for ${a.name || 'agent'}`"
                  placeholder="You are the … agent for {business}."></textarea>
        <span v-if="form.default_agent === a.name && a.name" class="chip info" style="align-self:flex-start">Default agent</span>
      </div>
    </SettingsGroup>
  </template>
  <SaveBar platform :dirty="dirty" :saving="saving" @save="save" @discard="discard" />
</template>

<script setup>
import { computed } from "vue";
import AppIcon from "../../components/AppIcon.vue";
import SaveBar from "../../components/SaveBar.vue";
import SegControl from "../../components/SegControl.vue";
import SettingsGroup from "../../components/SettingsGroup.vue";
import { useAdminSection } from "../../composables/useAdminSection.js";
import SettingsRow from "../../components/SettingsRow.vue";

const { form, dirty, saving, save, discard, ready } = useAdminSection("agents");
const named = computed(() => (form.starters || []).filter((a) => (a.name || "").trim()));

function add() { form.starters.push({ name: "", description: "", color: "#1F6FEB", instructions: "" }); }
function remove(i) {
  const [gone] = form.starters.splice(i, 1);
  if (gone.name === form.default_agent) form.default_agent = named.value[0]?.name || "";
}
</script>

<style scoped>
.starter { display: flex; flex-direction: column; gap: 10px; padding: 16px 18px; border-top: 1px solid var(--bd); }
.starter:first-child { border-top: 0; }
.swatch { width: 40px; height: 40px; padding: 0; border: 1px solid var(--bd); border-radius: 10px; background: none; cursor: pointer; }
</style>
