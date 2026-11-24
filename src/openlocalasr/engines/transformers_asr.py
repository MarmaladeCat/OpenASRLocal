"""Local-only whole-utterance inference for pinned Transformers ASR checkpoints."""

import os
import threading


class TransformersEngine:
    def __init__(self, provider, directory, threads):
        import torch
        import transformers

        torch.set_num_threads(max(1, threads))
        self.device = os.getenv("OPENLOCALASR_FUNASR_DEVICE", "cpu")
        self.dtype = torch.float32
        if self.device == "cuda":
            self.dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        cls = getattr(
            transformers,
            {
                "whisper": "WhisperForConditionalGeneration",
                "voxtral_realtime": "VoxtralRealtimeForConditionalGeneration",
                "nemotron_streaming": "Nemotron3_5AsrForRNNT",
                "vibevoice_asr": "VibeVoiceAsrForConditionalGeneration",
                "parakeet": "ParakeetForTDT",
                "qwen3_asr": "Qwen3ASRForConditionalGeneration",
            }[provider],
        )
        self.provider = provider
        self.lock = threading.Lock()
        self.processor = transformers.AutoProcessor.from_pretrained(
            directory, local_files_only=True, trust_remote_code=False
        )
        self.model = (
            cls.from_pretrained(
                directory, local_files_only=True, use_safetensors=True, dtype=self.dtype
            )
            .to(self.device)
            .eval()
        )
        print(f"[{provider}] ASR model device: {next(self.model.parameters()).device}", flush=True)

    def transcribe(self, pcm_bytes):
        import numpy as np
        import torch

        audio = np.frombuffer(pcm_bytes, dtype="<i2").astype("float32") / 32768
        with self.lock, torch.inference_mode():
            if self.provider in ("qwen3_asr", "vibevoice_asr"):
                if self.provider == "vibevoice_asr":
                    import soxr

                    audio = soxr.resample(
                        audio, 16000, self.processor.feature_extractor.sampling_rate
                    )
                batch = self.processor.apply_transcription_request(audio, return_tensors="pt")
                batch = batch.to(self.device, self.dtype)
                ids = self.model.generate(**batch, max_new_tokens=512, do_sample=False)
                new_ids = ids[0, batch.input_ids.shape[1] :]
                return self.processor.decode(new_ids, return_format="transcription_only").strip()
            if self.provider == "voxtral_realtime":
                batch = self.processor(audio, sampling_rate=16000, return_tensors="pt").to(
                    self.device, self.dtype
                )
                ids = self.model.generate(**batch)
            elif self.provider == "whisper":
                # Preserve the second half of a 30–60s WAV. Whisper's native long-form
                # decoder consumes untruncated features and requires timestamp tokens.
                long_form = len(audio) > 30 * 16000
                batch = self.processor(
                    audio,
                    sampling_rate=16000,
                    return_tensors="pt",
                    return_attention_mask=True,
                    truncation=False,
                    padding="longest" if long_form else "max_length",
                )
                ids = self.model.generate(
                    **batch.to(self.device, self.dtype),
                    task="transcribe",
                    return_timestamps=long_form,
                    do_sample=False,
                )
            else:
                batch = self.processor(audio, sampling_rate=16000, return_tensors="pt")
                ids = self.model.generate(
                    **batch.to(self.device, self.dtype), return_dict_in_generate=True
                ).sequences
            return self.processor.batch_decode(ids, skip_special_tokens=True)[0].strip()
