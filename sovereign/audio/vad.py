import numpy as np

from faster_whisper.vad import get_vad_model


class StreamingVAD:

    SAMPLE_RATE = 16000
    FRAME_SIZE = 512
    CONTEXT_SIZE = 64

    def __init__(self):
        self.session = get_vad_model().session
        self.reset()

    def reset(self):
        self.h = np.zeros(
            (1, 1, 128), dtype=np.float32
        )

        self.c = np.zeros(
            (1, 1, 128), dtype=np.float32
        )

        self.context = np.zeros(
            (1, self.CONTEXT_SIZE),
            dtype=np.float32,
        )

    def probability(self, frame):

        frame = np.asarray(
            frame, dtype=np.float32
        ).reshape(-1)

        if frame.size != self.FRAME_SIZE:
            raise ValueError(
                "VAD requires exactly 512 samples."
            )

        audio = np.concatenate(
            [self.context, frame.reshape(1, -1)],
            axis=1,
        )

        output, self.h, self.c = self.session.run(
            None,
            {
                "input": audio,
                "h": self.h,
                "c": self.c,
            },
        )

        self.context = frame[
            -self.CONTEXT_SIZE:
        ].reshape(1, -1).copy()

        return float(output.reshape(-1)[0])
