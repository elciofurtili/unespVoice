<template>
  <VaForm ref="form" @submit.prevent="submit">
    <h1 class="font-semibold text-4xl mb-4">Sign up</h1>
    <p class="text-base mb-4 leading-5">
      Have an account?
      <RouterLink :to="{ name: 'login' }" class="font-semibold text-primary">Login</RouterLink>
    </p>
    <VaInput
      v-model="formData.name"
      :rules="[validators.required]"
      class="mb-4"
      label="Full Name"
      type="text"
    />
    <VaInput
      v-model="formData.email"
      :rules="[validators.required, validators.email]"
      class="mb-4"
      label="Email"
      type="email"
    />
    <VaSelect
      v-model="formData.org"
      :options="orgOptions"
      text-by="text"
      value-by="value"
      clearable
      class="mb-4"
      label="Organization (optional)"
    />
    <VaValue v-slot="isPasswordVisible" :default-value="false">
      <VaInput
        ref="password1"
        v-model="formData.password"
        :rules="passwordRules"
        :type="isPasswordVisible.value ? 'text' : 'password'"
        class="mb-4"
        label="Password"
        messages="Password should be 8+ characters: letters, numbers, and special characters."
        @clickAppendInner.stop="isPasswordVisible.value = !isPasswordVisible.value"
      >
        <template #appendInner>
          <VaIcon
            :name="isPasswordVisible.value ? 'mso-visibility_off' : 'mso-visibility'"
            class="cursor-pointer"
            color="secondary"
          />
        </template>
      </VaInput>
      <VaInput
        ref="password2"
        v-model="formData.repeatPassword"
        :rules="[
          (v) => !!v || 'Repeat Password field is required',
          (v) => v === formData.password || 'Passwords don\'t match',
        ]"
        :type="isPasswordVisible.value ? 'text' : 'password'"
        class="mb-4"
        label="Repeat Password"
        @clickAppendInner.stop="isPasswordVisible.value = !isPasswordVisible.value"
      >
        <template #appendInner>
          <VaIcon
            :name="isPasswordVisible.value ? 'mso-visibility_off' : 'mso-visibility'"
            class="cursor-pointer"
            color="secondary"
          />
        </template>
      </VaInput>
    </VaValue>

    <div class="flex justify-center mt-4">
      <VaButton class="w-full" :loading="isSubmitting" @click="submit">Create account</VaButton>
    </div>
  </VaForm>
</template>

<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useForm, useToast } from 'vuestic-ui'
import { apiRequest, OrgItem } from '../../services/api'
import { validators } from '../../services/utils'
import { useUserStore } from '../../stores/user-store'

const { validate } = useForm('form')
const { push } = useRouter()
const { init } = useToast()
const userStore = useUserStore()
const isSubmitting = ref(false)
const orgOptions = ref<Array<{ text: string; value: number }>>([])

const formData = reactive({
  name: '',
  email: '',
  org: null as number | null,
  password: '',
  repeatPassword: '',
})

onMounted(async () => {
  try {
    const orgs = await apiRequest<OrgItem[]>('/orgs/')
    orgOptions.value = orgs.map((o) => ({ text: o.name, value: o.id }))
  } catch {
    // Non-blocking if API is offline during initial render
  }
})

const submit = async () => {
  if (!validate()) return
  isSubmitting.value = true
  try {
    await userStore.register({
      name: formData.name,
      email: formData.email,
      password: formData.password,
      org: formData.org,
    })
    init({ message: "You've successfully signed up to unespVoice", color: 'success' })
    push({ name: 'dashboard' })
  } catch (err) {
    init({ message: err instanceof Error ? err.message : 'Signup failed', color: 'danger' })
  } finally {
    isSubmitting.value = false
  }
}

const passwordRules: ((v: string) => boolean | string)[] = [
  (v) => !!v || 'Password field is required',
  (v) => (v && v.length >= 8) || 'Password must be at least 8 characters long',
  (v) => (v && /[A-Za-z]/.test(v)) || 'Password must contain at least one letter',
  (v) => (v && /\d/.test(v)) || 'Password must contain at least one number',
  (v) => (v && /[!@#$%^&*(),.?":{}|<>]/.test(v)) || 'Password must contain at least one special character',
]
</script>
