<template>
  <template v-if="ready">
    <SettingsGroup title="SMTP server" desc="Used to send email confirmation links. Most providers work: Gmail, Outlook, Zoho, SendGrid, Mailgun, Amazon SES, Brevo.">
      <SettingsRow title="Server">
        <div class="ad-row">
          <input v-model="form.host" class="input" style="width:240px" placeholder="smtp.gmail.com" aria-label="SMTP host">
          <input v-model.number="form.port" class="input" type="number" min="1" max="65535" style="width:100px" aria-label="Port">
        </div>
      </SettingsRow>
      <SettingsRow title="Security" desc="STARTTLS on port 587 is the usual choice; SSL on 465.">
        <SegControl v-model="form.security" label="Security" style="width:300px"
                    :options="[{ value: 'starttls', label: 'STARTTLS' }, { value: 'ssl', label: 'SSL' }, { value: 'none', label: 'None' }]"
                    @update:model-value="suggestPort" />
      </SettingsRow>
      <SettingsRow title="Username" desc="Usually your full email address. Leave empty if the server doesn’t need a login.">
        <input v-model="form.username" class="input" style="width:280px" autocomplete="off" aria-label="Username">
      </SettingsRow>
      <SettingsRow title="Password" :desc="form.password_set ? 'A password is saved. Type a new one to replace it.' : 'For Gmail and Outlook, use an app password, not your normal one.'">
        <div class="ad-row">
          <input v-model="form.password" class="input" type="password" autocomplete="new-password" style="width:240px"
                 :placeholder="form.password_set ? '•••••••• saved' : ''" aria-label="Password">
          <button v-if="form.password_set" class="btn out" type="button" @click="clearPassword">Remove</button>
        </div>
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup title="Sender" desc="What people see in their inbox.">
      <SettingsRow title="From address" desc="Must be an address your SMTP provider lets you send from.">
        <input v-model="form.from_email" class="input" type="email" style="width:280px" placeholder="no-reply@your-domain.com" aria-label="From address">
      </SettingsRow>
      <SettingsRow title="From name">
        <input v-model="form.from_name" class="input" style="width:280px" placeholder="Agentry" aria-label="From name">
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup title="Send a test" desc="Uses what’s on this page, even before you save. Real emails use the saved settings.">
      <SettingsRow title="Send to">
        <div class="ad-row">
          <input v-model="testTo" class="input" type="email" style="width:260px" aria-label="Test recipient">
          <button class="btn out" type="button" :disabled="testing" @click="test">{{ testing ? "Sending…" : "Send test email" }}</button>
        </div>
      </SettingsRow>
    </SettingsGroup>
  </template>
  <SaveBar platform :dirty="dirty" :saving="saving" @save="save" @discard="discard" />
</template>

<script setup>
import { ref } from "vue";
import SaveBar from "../../components/SaveBar.vue";
import SegControl from "../../components/SegControl.vue";
import SettingsGroup from "../../components/SettingsGroup.vue";
import SettingsRow from "../../components/SettingsRow.vue";
import { useAdminSection } from "../../composables/useAdminSection.js";
import { post } from "../../api.js";
import { session } from "../../session.js";
import { fail, toast } from "../../utils.js";

const { form, dirty, saving, save, discard, ready } = useAdminSection("email");
const testTo = ref(session.user?.email || "");
const testing = ref(false);

function clearPassword() { form.password = ""; form.password_clear = true; form.password_set = false; }
function suggestPort(v) {
  if (v === "ssl" && (form.port === 587 || form.port === 25)) form.port = 465;
  if (v === "starttls" && form.port === 465) form.port = 587;
}

async function test() {
  testing.value = true;
  try {
    const r = await post("/admin/test/email", { to: testTo.value, settings: { ...form } });
    toast(dirty.value ? `Test email sent to ${r.to}. Press Save changes so real emails use these settings.` : `Test email sent to ${r.to}`);
  } catch (e) { fail(e); }
  testing.value = false;
}
</script>
