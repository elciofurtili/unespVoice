<template>
  <div class="flex flex-col gap-4">
    <h1 class="page-title">Frequently Asked Questions</h1>

    <VaCard>
      <VaCardContent class="flex flex-col gap-4">
        <VaCollapse header="What is Imagined Speech (Fala Imaginada)?">
          <p class="text-sm leading-6">
            Imagined speech (verbal imagination) is the internal mental process where a person speaks or hears words
            in their mind without producing audible sound. Brain-Computer Interfaces (EEG) capture neural activity
            paired with spoken reference recordings to train computational and AI models.
          </p>
        </VaCollapse>

        <VaCollapse header="What is inside a .unpv file?">
          <p class="text-sm leading-6">
            The <code>.unpv</code> format is a lossless container archive containing:
            (1) the untouched raw EEG recording under <code>raw/eeg/</code>,
            (2) the untouched raw Audio recording under <code>raw/audio/</code>, and
            (3) a structured <code>metadata.xml</code> file storing package name, creation date, raw size, SHA-256
            checksums, and Temporal Track (<code>&lt;times&gt;</code>) alignment intervals.
          </p>
        </VaCollapse>

        <VaCollapse header="Which EEG file formats are supported?">
          <p class="text-sm leading-6">
            unespVoice supports raw EEG formats from any device, including <code>.EDF</code>, <code>.EDF+</code>,
            <code>.BDF</code>, <code>.CDF</code>, <code>.MAT</code>, <code>.TXT</code>, <code>.CSV</code>,
            <code>.VHDR/.VMRK/.EEG</code>, <code>.FIF</code>, <code>.SET</code>, and <code>.GDF</code>.
            Raw files are never modified or lossily re-encoded.
          </p>
        </VaCollapse>

        <VaCollapse header="How can external AI / Machine Learning pipelines consume the datasets?">
          <p class="text-sm leading-6">
            External tools can query <code>GET /api/datasets/export/</code> for a machine-readable JSON manifest of
            all public <code>.unpv</code> packages and download either the full <code>.unpv</code> bundle or the
            untouched raw EEG/Audio streams directly. Full interactive API documentation is available at
            <code>/api/docs/</code>.
          </p>
        </VaCollapse>

        <VaCollapse header="How is unespVoice licensed and governed?">
          <p class="text-sm leading-6">
            unespVoice is Open Source under the MIT License. Submissions must follow institutional ethics guidelines
            and data protection laws (LGPD/GDPR): only anonymized datasets should be uploaded to public instances.
          </p>
        </VaCollapse>
      </VaCardContent>
    </VaCard>
  </div>
</template>
