<template>
  <!-- A translated sentence with markup inside. k="We sent a link to {email}." plus a slot named "email" holding the bold address.
       Translators can move {email} anywhere in the sentence; each {name} is filled by the slot of that name. -->
  <template v-for="(p, i) in parts" :key="i"><slot v-if="p.slot" :name="p.slot" /><template v-else>{{ p.text }}</template></template>
</template>

<script setup>
import { computed } from "vue";
import { t } from "../i18n.js";

const props = defineProps({ k: { type: String, required: true }, params: { type: Object, default: undefined } });
const parts = computed(() => t(props.k, props.params).split(/(\{\w+\})/).filter(Boolean)
  .map((s) => (/^\{\w+\}$/.test(s) ? { slot: s.slice(1, -1) } : { text: s })));
</script>
