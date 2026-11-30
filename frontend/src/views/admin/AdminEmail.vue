<template>
  <template v-if="ready">
    <SettingsGroup :title="t('SMTP server')" :desc="t('Used to send email confirmation links. Most providers work: Gmail, Outlook, Zoho, SendGrid, Mailgun, Amazon SES, Brevo.')">
      <SettingsRow :title="t('Server')">
        <div class="ad-row">
          <input v-model="form.host" class="input" style="width:240px" :placeholder="t('smtp.gmail.com')" :aria-label="t('SMTP host')">
          <input v-model.number="form.port" class="input" type="number" min="1" max="65535" style="width:100px" :aria-label="t('Port')">
        </div>
      </SettingsRow>
      <SettingsRow :title="t('Security')" :desc="t('STARTTLS on port 587 is the usual choice; SSL on 465.')">
        <SegControl v-model="form.security" :label="t('Security')" style="width:300px"
                    :options="[{ value: 'starttls', label: t('STARTTLS') }, { value: 'ssl', label: t('SSL') }, { value: 'none', label: t('None') }]"
                    @update:model-value="suggestPort" />
      </SettingsRow>
      <SettingsRow :title="t('Username')" :desc="t('Usually your full email address. Leave empty if the server doesn’t need a login.')">
        <input v-model="form.username" class="input" style="width:280px" autocomplete="off" :aria-label="t('Username')">
      </SettingsRow>
      <SettingsRow :title="t('Password')" :desc="form.password_set ? t('A password is saved. Type a new one to replace it.') : t('For Gmail and Outlook, use an app password, not your normal one.')">
        <div class="ad-row">
          <input v-model="form.password" class="input" type="password" autocomplete="new-password" style="width:240px"
                 :placeholder="form.password_set ? t('•••••••• saved') : ''" :aria-label="t('Password')">
          <button v-if="form.password_set" class="btn out" type="button" @click="clearPassword">{{ t("Remove") }}</button>
        </div>
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup :title="t('Sender')" :desc="t('What people see in their inbox.')">
      <SettingsRow :title="t('From address')" :desc="t('Must be an address your SMTP provider lets you send from.')">
        <input v-model="form.from_email" class="input" type="email" style="width:280px" :placeholder="t('no-reply@your-domain.com')" :aria-label="t('From address')">
      </SettingsRow>
      <SettingsRow :title="t('From name')">
        <input v-model="form.from_name" class="input" style="width:280px" :placeholder="t('Agentry')" :aria-label="t('From name')">
      </SettingsRow>
    </SettingsGroup>

    <SettingsGroup :title="t('Send a test')" :desc="t('Uses what’s on this page, even before you save. Real emails use the saved settings.')">
      <SettingsRow :title="t('Send to')">
        <div class="ad-row">
          <input v-model="testTo" class="input" type="email" style="width:260px" :aria-label="t('Test recipient')">
          <button class="btn out" type="button" :disabled="testing" @click="test">{{ testing ? t("Sending…") : t("Send test email") }}</button>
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
import { t } from "../../i18n.js";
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
    toast(dirty.value ? t("Test email sent to {to}. Press Save changes so real emails use these settings.", { to: r.to }) : t("Test email sent to {to}", { to: r.to }));
  } catch (e) { fail(e); }
  testing.value = false;
}
</script>
