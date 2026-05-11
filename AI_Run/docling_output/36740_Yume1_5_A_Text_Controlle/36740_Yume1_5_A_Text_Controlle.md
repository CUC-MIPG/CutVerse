# 36740_Yume1_5_A_Text_Controlle

Source: `tests/36740_Yume1_5_A_Text_Controlle.pdf`
Total pages: 12

## Page 1

Yume1.5: A Text-Controlled Interactive World Generation Model
Anonymous CVPR submission
Conditions
Autoregressive
Generation
Controls
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
A
W
D
S
↑
↓
→
←
A
W
D
S
↑
↓
→
←
A
D
S
↑
↓
→
←
W
A
D
S
↑
↓
→
←
W
D
S
↑
↓
→
W
A
←
D
S
↑
↓
→
W
A
←
D
S
↑
↓
→
W
A
←
D
S
↑
↓
→
W
A
←
D
S
W
A
Person 
Movement
↑
↓
→
←
Camera 
Movement
Event description: A ghost appeared.
Text-to-World   Generation
Image-to-World Generation
Event Editing
A stylish woman walks down a
Tokyo street filled with glowing
neon and animated city signage.
1.5
Figure 1. Our Yume1.5 framework supports three interactive generation modes: text-to-world generation from descriptions, image-to-
world generation from static images, and text-based event editing. All modes are controlled through continuous keyboard inputs for person
and camera movements, enabling autoregressive generation of explorable and persistent virtual worlds. We have included demo videos in
the supplementary materials.
Abstract
Recent approaches have demonstrated the promise of us-
001
ing diffusion models to generate interactive and explorable
002
worlds. However, most of these methods face critical chal-
003
lenges such as excessively large parameter sizes, reliance
004
on lengthy inference steps, and rapidly growing histori-
005
cal context, which severely limit real-time performance and
006
lack text-controlled generation capabilities.
To address
007
these challenges, we propose Yume1.5, a novel frame-
008
work designed to generate realistic, interactive, and contin-
009
uous worlds from a single image or text prompt. Yume1.5
010
achieves this through a carefully designed framework
011
that supports keyboard-based exploration of the gener-
012
ated worlds. The framework comprises three core compo-
013
nents: (1) a long-video generation method combining uni-
014
fied context compression and linear attention; (2) a context
015
compression-based bidirectional attention distillation ap-
016
proach with an enhanced text embedding scheme for real-
017
time streaming video generation. Yume1.5 achieves an
018
average generation speed of 12 fps at 540p resolution using
019
only a single A100 GPU; (3) a text-controlled method for
020
generating world events. We have provided the codebase
021
in the supplementary material. The model weights and full
022
codebase will be made public.
023
1. Introduction
024
Video diffusion models [2, 3, 8, 20, 22, 27, 27, 29], which
025
have shown remarkable capabilities in synthesizing high-
026
fidelity and temporally coherent visual content [3, 14],
027
present a promising avenue to realize such a sophisti-
028
cated interactive world generation task. Recently, the auto-
029
mated generation of vast, interactive, and persistent virtual
030
worlds [1, 40] has advanced rapidly, driven by progress in
031
generative models and the growing demand for immersive
032
experiences in domains such as world simulation, interac-
033
tive entertainment [17], and virtual embodiment [34, 40].
034
However, existing video diffusion methods face sig-
035
nificant challenges in generating interactive and realistic
036
1
REDACTED
REDACTED

## Page 2

videos. The main bottlenecks include: (1) Limited Gen-
037
eralizability: Most methods [34, 40] are trained on game
038
datasets, creating a domain gap that makes it difficult to
039
generate realistic dynamic urban scenes. (2) High Gener-
040
ation Latency: The high computational cost of diffusion
041
models hinders real-time continuous generation required for
042
unlimited exploration, thus limiting interactivity. (3) Insuf-
043
ficient Text Control Capability: Existing methods [34, 40]
044
utilize images to generate videos and only keyboard, mouse
045
control is supported but lack text control capability and can-
046
not generate random events.
047
To address these limitations, we propose the Yume1.5,
048
which generates interactive infinite video worlds from sin-
049
gle images in an autoregressive manner [21].
Through
050
systematic optimization across three key dimensions,
051
Yume1.5 achieves intuitive and stable camera control via
052
keyboard inputs while significantly enhancing visual qual-
053
ity and continuity in complex scene generation:
054
(1) Long Video Generation via Joint Temporal-
055
Spatial-Channel Modeling (TSCM). We observe that ex-
056
isting methods suffer from either slow inference speed [38]
057
as video duration increases. To overcome this, we design
058
a joint temporal-spatial and channel compression approach:
059
historical frames are compressed along temporal-spatial di-
060
mensions for input to the DiT [24], while channel-wise
061
compressed features are processed by a parallel linear DiT.
062
This design significantly reduces memory consumption and
063
improves inference speed.
064
(2) Acceleration Method.
Through synergistic opti-
065
mization combining score distillation, we substantially en-
066
hance sampling efficiency while maintaining visual quality.
067
Considering that the model suffers from error accumula-
068
tion during inference, where fewer inference steps lead to
069
more severe error accumulation, we designed an approach
070
similar to Self-Forcing [15] to mitigate this issue. Unlike
071
Self-Forcing, however, we replace the KV cache with our
072
proposed TSCM, establishing a novel training paradigm.
073
(3) Text-Controlled World Event Generation. Observ-
074
ing the absence of text-based generation capabilities in prior
075
models [21, 40], we enable event generation through careful
076
architectural design and a mixed-dataset training strategy,
077
achieving this capability with minimal data requirements.
078
In summary, Yume1.5 represents a significant advance-
079
ment in generating high-quality, dynamic, and interactive
080
worlds. Our main contributions are as follows:
081
• We propose Joint Temporal-Spatial-Channel Modeling
082
(TSCM) for infinite-context generation, which maintains
083
stable sampling speed despite increasing context length.
084
• We integrate Self-Forcing with TSCM to accelerate
085
Yume1.5’s inference while reducing error accumulation.
086
• Through careful dataset and model architecture design,
087
Yume1.5 achieves superior performance on both world
088
generation and editing.
089
2. Related Works
090
2.1. World Generation with Video Diffusion Models
091
Diffusion models [13, 28], initially for image synthesis,
092
now underpin video generation.
The adoption of Latent
093
Diffusion Models (LDMs) was pivotal for efficiency, lead-
094
ing to works like Video LDM [4] which integrated tempo-
095
ral awareness for high-resolution video. Early text-to-video
096
breakthroughs, including Imagen Video [14] and Make-A-
097
Video [27], demonstrated the potential of this domain. The
098
field has since advanced significantly in scale and architec-
099
ture. Large-scale models like Google’s Lumiere [2], fea-
100
turing a Space-Time U-Net, and OpenAI’s Sora [5], with
101
its diffusion transformer, have greatly improved the gener-
102
ation of long, coherent, and high-fidelity videos. Concur-
103
rently, the open-source ecosystem has flourished, with Sta-
104
ble Video Diffusion [3] providing a robust baseline, and re-
105
cent efforts such as HunyuanVideo [20], MoChi-Diffusion-
106
XL [22], Step-Video-T2V [29], and SkyReels-V2 [8] con-
107
tinue to push the boundaries. Building on these powerful
108
video generation capabilities, recent research focuses on
109
creating directly controllable worlds. Examples include Ge-
110
nie [6] for generating action-controllable 2D worlds, and
111
GAIA-1 [33] for realistic driving simulations. To ensure
112
long-term consistency, which is critical for exploration,
113
frameworks like StreamingT2V [12] for extendable videos,
114
Matrix-Game [40] for interactive games, and WORLD-
115
MEM [34] for memory-enhanced coherence have been pro-
116
posed. Based on these advanced foundation models, we
117
built Yume1.5 for realistic dynamic world exploration.
118
2.2. Camera Control in Video Generation
119
Precise camera control is crucial for customizable video
120
generation.
While early models lacked explicit control
121
mechanisms, recent research has focused on conditioning
122
video diffusion models directly on camera parameters. A
123
significant body of work enables control via explicit camera
124
trajectories. MotionCtrl [32] introduced a unified controller
125
for camera and object motion using pose sequences. Direct-
126
a-Video [35] provided decoupled control of camera pan/-
127
zoom, and CameraCtrl [11] proposed a plug-and-play mod-
128
ule for integrating pose control into existing models. This
129
was later extended by CameraCtrlII [39] for iterative, long-
130
form video exploration. Training-free approaches have also
131
emerged, such as CamTrol [10], which manipulates latent
132
noise priors to guide the camera without model fine-tuning.
133
These methods typically rely on sequences of absolute cam-
134
era poses to define the trajectory, requiring precise specifi-
135
cation of camera parameters at each timestep. In contrast
136
to these approaches that require fine-grained adjustments to
137
explicit camera paths, we achieves intuitive keyboard-based
138
control by discretizing the camera pose space.
139
2
REDACTED

## Page 3

Original: A
vivid European-style city street scene in bright
summer daylight. ... , and a sidewalk cafe on the right where
people are seated or standing.
New: People are moving aside to avoid the street sprinkler. 
1
2
3
4
Figure 2. An example of re-annotating the dataset. The original
and new captions are used for T2V and I2V training, respectively.
2.3. Long Video Generation
140
Several recent works have explored methods for long video
141
generation. SkyReels V2 [9] adopts a diffusion forcing [7]
142
framework and employs a sliding window approach, us-
143
ing the last few generated frames as ”historical context”
144
or conditioning to predict and generate subsequent video
145
segments. CausVid [37] combines KV cache [30] with a
146
diffusion model to enable autoregressive inference. Self-
147
Forcing [15] improves upon CausVid by forcing the model
148
to predict the next frame based on its own previously gener-
149
ated frames (which already contain errors), thereby reduc-
150
ing the error accumulation observed in CausVid. However,
151
these methods do not adequately address the issue of in-
152
creasing memory consumption or computational load as the
153
generated video length grows, and merely truncate previous
154
frames in a simplistic manner. Unlike these methods, our
155
approach does not require prematurely truncating historical
156
context information to alleviate computational load.
157
3. Data Processing
158
To enhance model training, we have constructed and inte-
159
grated multiple datasets, enabling the model to possess both
160
Text-to-Video and Image-to-Video capabilities.
161
vocab camera =























→: Camera turns right (→).
←: Camera turns left (←)
↑: Camera tilts up (↑)
↓: Camera tilts down (↓)
↑←: Camera tilts up and turns right (↑→)
↓→: Camera tilts down and turns right (↓→)
↓←: Camera tilts down and turns left (↓←)
· : Camera remains still (·).
(1)
162
vocab human =



























W : Camera moves forward (W).
A : Camera moves left (A).
S : Camera moves backward (S).
D : Camera moves right (D).
W+A : Camera moves forward and left (W+A).
W+D : Camera moves forward and right (W+D).
S+D : Camera moves backward and right (S+D).
S+A : Camera moves backward and left (S+A).
None : Camera stands still (·).
(2)
163
3.1. Sekai-Real-HQ
164
We employ Sekai-Real-HQ as our training dataset, which
165
constitutes a subset of Sekai [18] and contains large-scale
166
walking video clips with high-quality annotations including
167
camera motion trajectories and semantic labels. We have
168
made several modifications to the original Sekai-Real-HQ
169
dataset: (1)We utilize the [21] to derive keyboard control
170
signals from these datasets to condition the model’s genera-
171
tion. We use Eq. 1 and Eq. 2 to convert keyboard and mouse
172
controls into action descriptions for subsequent training.
173
(2)We have re-annotated the Sekai-Real-HQ dataset. While
174
the original annotations primarily describe the scene and
175
events occurring in the video, which we use for Text-
176
to-Video training, for Image-to-Video training we employ
177
InternVL3-78B [41] to generate descriptions focusing on
178
the events occurring in the video rather than the scene con-
179
text. This enables the trained model to acquire certain event
180
generation capabilities.
Figure 2 summarizes the differ-
181
ences between these annotation strategies. The new dataset
182
only modifies the captions for use as the I2V dataset, while
183
the original dataset serves as the T2V dataset.
184
3.2. Synthetic Dataset
185
Since we initialize our model using a pre-trained video dif-
186
fusion model, we employ a synthetic dataset to prevent
187
catastrophic forgetting and avoid overfitting to the Sekai-
188
Real-HQ dataset. We utilize captions from the Openvid [23]
189
dataset, which contains one million entries, and perform
190
similarity-based caption deduplication followed by random
191
sampling to obtain 80,000 captions. These captions are used
192
with Wan 2.1 [31] 14B to synthesize 80,000 720p videos.
193
We then compute Quality Scores for these videos using
194
VBench [16], rank them accordingly, and filter to retain the
195
top 50,000 videos. These selected videos are primarily used
196
for text-to-video training, helping to prevent degradation in
197
the model’s ability to generate standard videos.
198
3.3. Event Dataset
199
To enhance the model’s event generation capability, we cre-
200
ated a specialized event dataset. Volunteers recruited for
201
this task were compensated at rates meeting or exceeding
202
local minimum wage standards. They were instructed to
203
3
REDACTED

## Page 4

(a) DiT Block
Wan-
Encoder
Text 
Encoder
z
c�
�× DiT 
Blocks
Video
…
Long video
Noising，
Downsampling
(1,2,2),(1,4,4),...
Noising，
Downsampling
(1,2,2)
History Tokens
 Tokens
Concatenate
Wan-
Encoder
Wan-
Encoder
DiT 
Input Image
Inference
Inference
Eq. 4
(c) History Tokens Downsampling
Caption
Person moves 
forward (W).
Camera turns 
left (←).
 Action description
This video depicts 
a city walk scene 
with a first-person 
view. 
Predicted Frames
Memory (Low compression ratio)
Memory (High compression ratio)
Inference
Chunk-based autoregressive generation
Event description 
Text 
Encoder
��
Concat
History 
Tokens
Wan-
Encoder
Noising，
Downsampling
(2,4,4)
History Tokens
Self-Attention
Cross-
Attention
Adaln-zero
Adaln-zero
��
FC
�
MatMul
MatMul
  k
�
�
�
ROPE
ROPE
 
�=�
�
�(��)� 
MatMul
Divide 
linear
FC
��
��
��∗��+ (1 −��) ∗�
Patchify
��
��
��
�
��
�
��
�
Concat
��
�
�������
Concat
�������
��
�
�������
��
��
(b) Training
(d) Inference
��+1
��
�+1
��
�+1
UnPatchify
Figure 3. Core components of Yume1.5. (a) DiT Block with linear attention for efficient feature fusion. (b) Training pipeline with
decomposed event and action descriptions. (c) Adaptive history tokens downsampling with varying compression rates based on temporal
distance. (d) Chunk-based autoregressive inference with dual-compression memory management.
write descriptions across four scenario categories: urban
204
daily life (e.g., observing two cats playing), sci-fi (e.g., en-
205
countering a UFO), fantasy (e.g., a fire-breathing dragon ap-
206
pearing and breathing fire), and weather phenomena (e.g.,
207
a sudden heavy rainfall). We collected 10,000 first-person
208
perspective images and utilized Wan 2.2 14B-I2V1 (selected
209
for optimal performance among open-source models con-
210
sidering cost constraints) to synthesize 10,000 image-to-
211
video sequences. From these, 4,000 videos that accurately
212
matched their corresponding scene descriptions were metic-
213
ulously screened through manual selection. These curated
214
videos are employed for text-to-video training.
215
Combined. Using these constructed datasets, we sepa-
216
rately combined them according to image-to-video and text-
217
to-video paradigms to obtain the final dataset.
218
4. Method
219
We propose a comprehensive framework for generating in-
220
teractive, realistic, and temporally coherent video worlds
221
through systematic innovations across multiple dimensions.
222
Our approach establishes a unified foundation for joint
223
text-to-video and image-to-video generation while address-
224
ing key challenges in long-term consistency and real-time
225
performance. The core contributions include: (1) a joint
226
TSCM strategy for efficient long-video generation; (2) a
227
real-time acceleration framework combining TSCM and
228
1https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B
Self-Forcing; and (3) an alternating training paradigm that
229
enables both world generation and exploration capabili-
230
ties. Collectively, these advancements facilitate the creation
231
of dynamic, interactive environments suitable for complex
232
real-world scene exploration.
233
4.1. Architecture Preliminary
234
We establish a foundational model for joint text-to-video
235
and image-to-video generation by adopting the methodol-
236
ogy proposed by Wan [31]. This approach initializes the
237
video generation process using a noise: z ∈RC×ft×h×w.
238
For text-to-video training, the text embedding c and z
239
which is then fed into the DiT backbone.
240
For the image-to-video model, given an image or video
241
condition zc ∈RC×fi×h×w, it is zero-padded to match
242
the dimensions C × ft × h × w. A binary mask Mc ∈
243
{0, 1}1×ft×h×w is constructed (where 1 indicates preserved
244
regions and 0 denotes regions to be generated). The condi-
245
tional input is fused via Mc · zc + (1 −Mc) · z and subse-
246
quently processed by the Wan DiT backbone. At this point,
247
z can be considered as consisting of historical frames zc and
248
predicted frames zp.
249
Our text encoding strategy differs from Wan’s approach.
250
While Wan processes the entire caption directly through T5,
251
we decompose the caption into Event Description and Ac-
252
tion Description as shown in Figure 3 (b), feeding them
253
separately into T5 [25]. The resulting embedded represen-
254
tations are concatenated afterward. The Event Description
255
4
REDACTED

## Page 5

specifies the target scene or event to be generated, while
256
the Action Description defines keyboard and mouse con-
257
trols. This methodology offers significant advantages: since
258
the set of possible Action Descriptions is finite, they can
259
be precomputed and cached efficiently.
Meanwhile, the
260
Event Description is processed only during the initial gener-
261
ation phase. As a result, our approach substantially reduces
262
T5 computational overhead during subsequent video infer-
263
ence steps. The model is trained using the Rectified Flow
264
loss [19].
265
4.2. Long Video Generation via Joint Temporal-
266
Spatial-Channel Modeling (TSCM)
267
Given the extended duration of video inference, the frame
268
count fi of the video condition zc progressively increases,
269
leading to substantial computational overhead. It is imprac-
270
tical to include all contextual frames in the computation.
271
Several existing methods aim to mitigate this issue:
272
(1) Sliding Window: A widely adopted approach that
273
selects consecutive recent frames within a window near the
274
current prediction frame. This method, however, tends to
275
result in the loss of historical frame information.
276
(2) Historical Frame Compression: Methods such as
277
FramePack [38] and Yume [21] compress historical frames,
278
applying less compression to frames closer to the prediction
279
frame and greater compression to those farther away. This
280
similarly leads to increased information loss in more distant
281
historical frames.
282
(3) Camera Trajectory-Based Search:
Approaches
283
like World Memory [34] leverage known camera trajecto-
284
ries to compute the field-of-view overlap between histori-
285
cal frames and the current frame to be predicted, selecting
286
frames with the highest overlap. This method is incompati-
287
ble with video models controlled via keyboard input. Even
288
with predicted camera trajectories, it remains difficult to ac-
289
curately estimate the trajectory under dynamic viewpoint
290
changes, often resulting in significant errors.
291
To address these limitations, our method proposes a
292
joint Temporal–Spatial–Channel modeling approach, im-
293
plemented in two steps. We consider applying temporal-
294
spatial compression and channel-wise compression sepa-
295
rately to the historical frames zc.
296
4.2.1. Temporal-Spatial Compression
297
For historical frames zc, we first apply temporal and spatial
298
compression: we perform random frame sampling at a rate
299
of 1 out of 32, followed by using a high-compression-ratio
300
Patchify. The compression scheme operates as follows:
301
Frames t −1 to t −2 :
(1, 2, 2)
Frames t −3 to t −6 :
(1, 4, 4)
Frames t −7 to t −23 :
(1, 8, 8)
...
...
Initial frame:
(1, 2, 2)
(3)
302
Here, (1, 2, 2) denotes downsampling rates of 1×, 2×,
303
and 2× along the temporal, height, and width dimensions
304
of zc, respectively. Similarly, (1, 4, 4) corresponds to down-
305
sampling rates of 1×, 4×, and 4× along the same dimen-
306
sions, and so forth. We achieve these varying downsam-
307
pling ratios by interpolating the Patchify weights within the
308
DiT. Compared to YUME, our approach of performing tem-
309
poral random frame sampling reduces both the parameter
310
count of Patchify and the computational load of the model.
311
We obtain the compressed representation ˆzc and process the
312
prediction frame through the original Patchify with a down-
313
sampling rate of (1, 2, 2). The compressed representation ˆzc
314
is then concatenated with the processed prediction frames
315
ˆzp, and the combined tensor is fed into the DiT Block.
316
4.2.2. Channel Compression
317
We apply further downsampling to the historical frames zc,
318
we pass the zc through a Patchify with a compression rate of
319
(8, 4, 4) and the channel dimension to 96, obtaining zlinear.
320
As shown in Figure 3 (a), these compressed historical to-
321
kens are fed into the DiT block. After the video tokens zl
322
pass through the cross-attention layer in the DiT block, they
323
are first processed by a fully connected (FC) layer for chan-
324
nel reduction, after extracting the predicted frames zl
p, con-
325
catenate them with zlinear. The combined tokens zfus are
326
fused via a linear attention layer to produce zl
fus. Finally,
327
zl
fus is passed through another FC layer to restore the chan-
328
nel dimension and then added element-wise to zl for feature
329
fusion: zl
fus[:, −Nl :] + zl, where Nl denotes the number of
330
tokens in the zl.
331
linear attention. Our design is illustrated in Figure 3 (a).
332
This approach draws inspiration from Linear Attention [26],
333
which is straightforward to implement. We project zl
fus
334
through fully connected layers to obtain the query ql, key
335
kl, and value vl representations, then replace the expo-
336
nential kernel function exp((kl)T ql) with a dot product
337
ϕ(kl)T ϕ(ql), where ϕ : Rd →Rn is the ReLU activation
338
function. The computation is defined as follows:
339
ol =
PN
i=1 vl
iϕ(kl
i)T 
ϕ(ql)
PN
j=1 ϕ(kl
j)T

ϕ(ql)
(4)
340
where N denotes the number of tokens in zl
fus. We then
341
compute
PN
j=1 ϕ(kl
j)T 
ϕ(ql) prior to applying ROPE to
342
5
REDACTED

## Page 6

�× DiT Blocks
TSCM
Sec. 4.2
Output
Generator
Output
Output
Caption
Caption
Caption
First Frame
History Frames
TSCM
Sec. 4.2
TSCM
Sec. 4.2
History Frames
Noise
Fake Model
Real Model
 Distribution Matching Loss
 Distribution Matching Gradient
Figure 4. Long-form video generation method.
ql and kt, while incorporating normalization layers q =
343
Norm(q),
k = Norm(k) to prevent gradient instability.
344
Typically, the attention output ot is passed through a linear
345
layer, so we apply a normalization layer before this compu-
346
tation:
347
ˆot = Norm(ot)W o
(5)
348
Summary. Since the computational cost of standard atten-
349
tion is sensitive to the number of input tokens, we compress
350
historical frames via temporal-spatial compression and pro-
351
cess them alongside the prediction frame using standard at-
352
tention within the DiT block. In contrast, as linear attention
353
is sensitive to the channel dimension, we apply channel-
354
wise compression to historical frames and fuse them with
355
the prediction frame in the linear attention layer of the DiT
356
block. Through this approach, we achieve joint temporal-
357
spatial-channel compression while preserving generation
358
quality.
359
4.3. Real-time Accelerate
360
We first train the pre-trained diffusion model on a mixed
361
dataset. We employ an alternating training strategy for text-
362
to-video and image-to-video tasks. Specifically, the model
363
is trained on text-to-video datasets at the current step and
364
switched to image-to-video datasets at the next step. This
365
approach equips the model with comprehensive capabilities
366
in world generation, editing, and exploration. The resulting
367
model is called the foundation model.
368
As illustrated in Figure 4, we first initialize the gener-
369
ator Gθ, fake model Gs, and real model Gt with weights
370
from a foundation model. The generator samples previous
371
frames from its own distribution and uses them as context
372
to generate new predicted frames. This process iterates, se-
373
quentially producing and assembling frames to form a clean
374
video sequence z0. We then convert the multi-step diffu-
375
sion model into a few-step generator Gθ [36] by minimizing
376
the expected KL divergence between the diffused real data
377
distribution and the generated data distribution across noise
378
levels t:
379
sreal(zt, t) = ∇zt log preal,t(zt)
= −zt −αtGreal(zt, t)
σ2
t
,
sfake(zt, t) = ∇zt log pfake,t(zt)
= −zt −αtGfake(zt, t)
σ2
t
,
∇LDMD = −Et
Z  sreal(F(Gθ(zt), t), t)
−sfake(F(Gθ(zt), t), t)
dGθ(z)
dθ
dz

.
(6)
380
where F is the forward diffusion at step t. The key distinc-
381
tion from DMD lies in using model-predicted data rather
382
than real data as video conditioning, thereby alleviating the
383
train-inference discrepancy and associated error accumula-
384
tion.
385
Our approach diverges from Self-Forcing by eliminating
386
the KV cache and introducing Temporal-Spatial-Channel
387
Modeling (TSCM), enabling utilization of substantially
388
longer contextual information.
389
6
REDACTED

## Page 7

5. Experiment
390
5.1. Experimental Settings
391
5.1.1. Training Details
392
We utilized the Wan2.2-5B2 as the pre-trained model. We
393
first conducted foundation model training with the follow-
394
ing configuration: video resolution of 704×1280, frame
395
rate of 16 FPS, batch size of 40, and the Adam optimizer
396
with a learning rate of 1e-5. The training was performed on
397
NVIDIA A100 GPUs for 10,000 iterations. Subsequently,
398
we conducted Self-Forcing with TSCM training under iden-
399
tical hyperparameters, except the number of iterations was
400
reduced to 600.
401
5.1.2. Evaluation Dataset
402
We employ the Yume-Bench [21] evaluation framework.
403
Yume-Bench assesses two core capabilities of the model:
404
visual quality and instruction following (camera motion
405
tracking), using six fine-grained metrics. For instruction
406
tracking evaluation, we examine whether the generated
407
videos correctly adhere to the intended walking direction
408
and camera movements.
For the remaining metrics, we
409
adopt the metrics from VBench [16], including subject con-
410
sistency, background consistency, motion smoothness, aes-
411
thetic quality, and imaging quality. The test data has a reso-
412
lution of 544 ×960, a frame rate of 16 FPS, and consists
413
of 96 frames in total.
We applied 4 inference steps for
414
Yume1.5.
415
5.2. Quantitative Results
416
5.2.1. Image-to-Video Generation
417
We compared several state-of-the-art (SOTA) image-to-
418
video generation models, including Wan-2.1 and Ma-
419
trixGame,
as shown in Table 1.
Our experimen-
420
tal results revealed that:
(1) Wan-2.1 citewan2025wan
421
and MatrixGame citezhang2025matrixgame shows limited
422
instruction-following capabilities in real world testset. (2)
423
Although Yume [21] demonstrates some degree of control-
424
lability, it struggles to generalize to real-world scenarios
425
and lacks sufficient scene replication control. In contrast,
426
our Yume1.5 excels in controllability, with its instruction-
427
following capability scoring 0.836, significantly outper-
428
forming other models. Although Yume [21] demonstrates
429
certain controllability, its reasoning capability remains lim-
430
ited. In comparison to these models, our Yume1.5 excels
431
in controllability, with its instruction-following score reach-
432
ing 0.836, significantly outperforming other models. We
433
find that Yume1.5 achieves an average generation speed
434
of 12 fps at 540p resolution using only a single A100 GPU.
435
We provide Text-to-Video (T2V) VBench metrics in the ap-
436
pendix.
437
2https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B
Table 1. Quality comparison of different models. IF: Instruc-
tion Following, SC: Subject Consistency, BC: Background Consis-
tency, MS: Motion Smoothness, AQ: Aesthetic Quality, IQ: Imag-
ing Quality. Wan-2.1 utilize text-based control. MatrixGame em-
ploys its own native keyboard/mouse control scheme.
Model
Time(s)↓
IF↑
SC↑
BC↑
MS↑AQ↑
IQ↑
Wan-2.1
311
0.057 0.859 0.899 0.961 0.494 0.695
MatrixGame
971
0.271 0.911 0.932 0.983 0.435 0.750
Yume
572
0.657 0.932 0.941 0.986 0.518 0.739
Yume1.5
8
0.836 0.932 0.945 0.985 0.506 0.728
1
2
3
4
5
6
The Number of video blocks
0.44
0.46
0.48
0.50
0.52
0.54
Aesthetic Score
+ Self-Forcing with TSCM
- Self-Forcing with TSCM
Figure 5. Aesthetic Score Dynamics in Long-video Generation.
1
2
3
4
5
6
The Number of video blocks
0.54
0.56
0.58
0.60
0.62
0.64
0.66
0.68
Image Quality
+ Self-Forcing with TSCM
- Self-Forcing with TSCM
Figure 6. Image Quality Dynamics in Long-video Generation.
5.2.2. Validation of Long-video Generation Performance
438
To evaluate the long-video generation capability of our
439
model, we conducted text-to-video generation tests, which
440
present greater challenges than image-to-video tasks. Since
441
the original Yume-Bench test data tends to encounter limi-
442
tations in long-video generation, we relabeled the test sam-
443
ples using InternVL3-78B to obtain improved captions for
444
text-to-video generation and estimated forward movement
445
controls. We compared models trained with and without
446
Self-Forcing with TSCM, using 4 and 20 sampling steps
447
respectively. For each 30-second generated video, we ex-
448
tracted 6 consecutive 5-second clips and computed both aes-
449
thetic quality and image quality scores for each segment,
450
then analyzed how these metrics evolved over time.
As
451
shown in Figure 6, the model trained with Self-Forcing and
452
TSCM demonstrates more stable aesthetic scores from the
453
4th to 6th video segments, achieving a final aesthetic score
454
7
REDACTED

## Page 8

2
4
6
8
10
12
14
16
18
The number of video blocks
0
1
2
3
4
5
6
7
8
Time (seconds)
Truncated at 8s
(Original: 12.41s)
Speed Comparison of Three Methods
TSCM
Spatial Compression
Full Context Input
Truncation Point
Figure 7. Speed Comparison of TSCM, Spatial Compression and
Full Context Input. The test resolution is 704×1280.
Table 2. Validation of distillation method effectiveness.
Model
IF↑
SC↑
BC↑MS↑AQ↑
IQ↑
TSCM
0.836 0.932 0.945 0.985 0.506 0.728
Spatial Compression 0.767 0.935 0.945 0.973 0.504 0.733
of 0.523 in the 6th segment - notably higher than the 0.442
455
achieved by the model without Self-Forcing and TSCM.
456
Similarly, Figure 5 reveals that the image quality scores of
457
the Self-Forcing with TSCM model remain more consistent
458
between the 5th and 6th segments, with the 6th segment at-
459
taining an image quality score of 0.601 compared to 0.542
460
for the baseline model.
461
5.3. Ablation study
462
5.3.1. Verification of TSCM
463
We established Yume1.5 model with TSCM removed as
464
the baseline. To validate the effectiveness of TSCM, we
465
trained a new model under identical training configurations
466
by removing TSCM and incorporating the spatial compres-
467
sion module from [21]. As shown in Table 2, our method
468
demonstrates significant improvement in the key metric of
469
Instruction Following.
This is likely because TSCM re-
470
duces the influence of motion directions inherent in histor-
471
ical frames on predicted frames, while other metrics show
472
minimal differences. We also compared the variation in au-
473
toregressive inference time across different methods as the
474
number of video blocks increases, as illustrated in Figure 7.
475
The results show that the method using TSCM maintains the
476
most stable change in autoregressive inference time with in-
477
creasing video blocks, reducing fluctuations caused by ex-
478
panding context. When the number of video blocks exceeds
479
8, the inference time per step remains constant. In contrast,
480
the full-context input method exhibits the slowest perfor-
481
mance, showing the largest gap compared to other methods
482
at the 3rd inference step.
483
5.4. Qualitative Results
484
As shown in Figure 8, our method demonstrates effective
485
camera control while achieving superior generation quality.
486
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
Wan 2.1
Matrix-
Game
Yume
Yume-
1.5
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
W
A
D
S
↑
←
↓
→
Figure 8. Qualitative generation results. All tests were conducted
at a resolution of 544×960, with Yume1.5 using 4 sampling steps
while all other methods employed 50 sampling steps.
Other visual results are included in the supplementary ma-
487
terials.
488
6. Conclusion
489
In this paper, we present Yume1.5, an interactive world
490
generation model that enables infinite video generation
491
from a single input image through autoregressive synthesis
492
while supporting intuitive keyboard-based camera control.
493
Our framework addresses three fundamental challenges in
494
dynamic world generation: limited generalizability across
495
domains, high computational latency, and insufficient text-
496
based control capabilities.
497
The key innovations of Yume1.5 include: (1) a joint
498
temporal-spatial-channel modeling approach that enables
499
efficient long video generation while maintaining tempo-
500
ral coherence; (2) an acceleration method that mitigates er-
501
ror accumulation during inference; and (3) text-controlled
502
world event generation capability achieved through careful
503
architectural design and mixed-dataset training.
504
We will envision extending Yume1.5 to support more
505
sophisticated world interactions and broader application
506
scenarios in virtual environments and simulation systems.
507
7. Limitations
508
Yume1.5 still exhibits certain generation artifacts, such as
509
vehicles moving backwards and characters walking in re-
510
verse. Performance tends to degrade in scenarios with ex-
511
tremely high crowd density. While increasing the resolution
512
from 540p to 720p provides some mitigation, these issues
513
persist to some extent. We attribute these limitations to the
514
constrained capacity of the 5B parameter model; however,
515
scaling to larger models would lead to prohibitively high
516
generation latency. Inspired by Wan2.2, we consider explor-
517
ing Mixture-of-Experts (MoE) architectures as a promising
518
direction to achieve both larger parameter counts and re-
519
duced inference latency.
520
8
REDACTED

## Page 9

References
521
[1] Niket Agarwal, Arslan Ali, Maciej Bala, Yogesh Bal-
522
aji, Erik Barker, Tiffany Cai, Prithvijit Chattopadhyay,
523
Yongxin Chen, Yin Cui, Yifan Ding, et al.
Cos-
524
mos world foundation model platform for physical ai.
525
arXiv preprint arXiv:2501.03575, 2025. 1
526
[2] Omer Bar-Tal, Hila Chefer, Omer Tov, Charles Her-
527
rmann, Roni Paiss, Shiran Zada, Ariel Ephrat, Jun-
528
hwa Hur, Guanghui Liu, Amit Raj, Yuanzhen Li,
529
Michael Rubinstein, Tomer Michaeli, Oliver Wang,
530
Deqing Sun, Tali Dekel, and Inbar Mosseri. Lumiere:
531
A space-time diffusion model for video generation,
532
2024. 1, 2
533
[3] Andreas Blattmann, Tim Dockhorn, Sumith Kulal,
534
Daniel Mendelevitch, Maciej Kilian, Dominik Lorenz,
535
Yam Levi, Zion English, Vikram Voleti, Adam Letts,
536
Varun Jampani, and Robin Rombach. Stable video dif-
537
fusion: Scaling latent video diffusion models to large
538
datasets, 2023. 1, 2
539
[4] Andreas Blattmann, Robin Rombach, Huan Ling,
540
Tim Dockhorn, Seung Wook Kim, Sanja Fidler, and
541
Karsten Kreis.
Align your latents: High-resolution
542
video synthesis with latent diffusion models. In Pro-
543
ceedings of the IEEE/CVF Conference on Computer
544
Vision and Pattern Recognition (CVPR), pp. 22563–
545
22575, 2023. 2
546
[5] Tim Brooks, Bill Peebles, Connor Holmes, Will
547
DePue, Yufei Guo, Li Jing, David Schnurr, Joe Tay-
548
lor, Troy Luhman, Eric Luhman, Clarence Ng, Ricky
549
Wang, and Aditya Ramesh. Video generation mod-
550
els as world simulators.
Technical report, OpenAI,
551
February 2024.
URL https://openai.com/
552
research / video - generation - models -
553
as-world-simulators. 2
554
[6] Jake Bruce, Michael D Dennis, Ashley Edwards, Jack
555
Parker-Holder, Yuge Shi, Edward Hughes, Matthew
556
Lai, Aditi Mavalankar, Richie Steigerwald, Chris
557
Apps, Yusuf Aytar, Stefan Bechtle, Sumit Bileschi,
558
Sebastian Borgeaud, Stephanie Borja, Arun Byravan,
559
Ken Caluwaerts, Marion Caron, Tiago Carvalho, An-
560
drew Cassirer, Yiding Chen, Michele Covell, Silvia
561
de Abreu, Andrew Fant, AMA Glaese, Tom Henighan,
562
Lennon Hughes, Egle Kasinskaite, Cosmin Kema,
563
Misha Kumar, Matt Kyle, Hubert Laur, Tom Lovitt,
564
Elliot Rutherford, Maria Rutherford, Martin Salz,
565
Laurent Sifre, John Simon, Oleksandr Smytnis, Tom
566
Valdevit, Oriol Vinyals, Greg Wayne, Jonathan Zack,
567
and Zhaosen Zhu. Genie: Generative interactive en-
568
vironments. In Sanjoy Dasgupta, Analia Gomez, An-
569
drew Lan, and Yee Whye Teh (eds.), Proceedings of
570
the 41st International Conference on Machine Learn-
571
ing (ICML), volume 235, pp. 4617–4640. PMLR, 09–
572
15 Jul 2024. 2
573
[8] Guibin Chen, Dixuan Lin, Jiangping Yang, Chunze
574
Lin, Juncheng Zhu, Mingyuan Fan, Hao Zhang, Sheng
575
Chen, Zheng Chen, Chengchen Ma, et al. Skyreels-v2:
576
Infinite-length film generative model. arXiv preprint
577
arXiv:2504.13074, 2025. 1, 2
578
[8] Hyung Won Chung, Noah Constant, Xavier Garcia,
579
Adam Roberts, Yi Tay, Sharan Narang, and Orhan Fi-
580
rat. Unimax: Fairer and more effective language sam-
581
pling for large-scale multilingual pretraining. arXiv
582
preprint arXiv:2304.09151, 2023.
583
[9] Shanghua Gao, Pan Zhou, Ming-Ming Cheng, and
584
Shuicheng Yan.
Masked diffusion transformer is
585
a strong image synthesizer.
In Proceedings of the
586
IEEE/CVF international conference on computer vi-
587
sion, pp. 23164–23173, 2023.
588
[10] Shuai Geng, Zexu Liu, Zuanbang Shang, Jinxiang
589
Chai, Chen Change Loy, and Ziwei Liu.
Training-
590
free camera control for video generation with text and
591
image prompts, 2024. 2
592
[11] Google
DeepMind.
SIMA:
A
Scalable,
In-
593
structable
Multiworld
Agent.
https : / /
594
deepmind.google/discover/blog/sima-
595
generalist-ai-agent-for-3d-virtual-
596
environments/, March 2024. Accessed: May 20,
597
2025.
598
[12] David Ha and J¨urgen Schmidhuber.
Recurrent
599
world models facilitate policy evolution.
In Samy
600
Bengio, Hanna Wallach, Hugo Larochelle, Kris-
601
ten Grauman, Nicol`o Cesa-Bianchi, and Roman
602
Garnett
(eds.),
Advances
in
Neural
Informa-
603
tion
Processing
Systems
31,
pp.
2451–2463.
604
Curran Associates, Inc., 2018.
URL https:
605
//papers.nips.cc/paper/2018/hash/
606
7512c32074c2314308c0951959dee873
-
607
Abstract.html.
608
[13] Yoav HaCohen, Mendi Shen, Daniel Dror, Daniel
609
Glickman, Rotem Mulayoff, Oran Shimony, Oran
610
Langman,
David Elyada,
Eden Kristal,
Evgeny
611
Bistrov, Eyal Molad, Hila Chefer, Michal Geyer, Shai
612
Bagon, Yedid Hoshen, and Tomer Michaeli.
LTX-
613
Video: Realtime video latent diffusion, 2025.
614
[14] Danijar Hafner, Jurgis Pasukonis, Jimmy Ba, and Tim-
615
othy Lillicrap.
Mastering diverse domains through
616
world models.
arXiv preprint arXiv:2301.04104,
617
2023.
618
[11] Hao He, Yinghao Xu, Yuwei Guo, Gordon Wetzstein,
619
Bo Dai, Hongsheng Li, and Ceyuan Yang. CameraC-
620
trl: Enabling camera control for text-to-video genera-
621
tion, 2024. 2
622
[12] Roberto
Henschel,
Levon
Khachatryan,
Hayk
623
Poghosyan, Daniil Hayrapetyan, Vahram Tadevosyan,
624
Zhangyang Wang, Shant Navasardyan, and Humphrey
625
Shi.
StreamingT2V: Consistent, dynamic, and ex-
626
9
REDACTED

## Page 10

tendable long video generation from text, 2024.
627
2
628
[13] Jonathan
Ho,
Ajay
Jain,
and
Pieter
Abbeel.
629
Denoising
diffusion
probabilistic
models.
In
630
Advances
in
Neural
Information
Process-
631
ing
Systems,
volume
33,
pp.
6840–6851,
632
2020.
URL
https : / / proceedings .
633
neurips . cc / paper / 2020 / file /
634
4c5bcfec8584af0d967f1ab10179ca4b
-
635
Paper.pdf. 2
636
[14] Jonathan Ho, William Chan, Chitwan Saharia, Jay
637
Whang, Ruiqi Gao, Alexey Gritsenko, Diederik P.
638
Kingma, Ben Poole, Mohammad Norouzi, David J.
639
Fleet, and Tim Salimans. Imagen video: High defi-
640
nition video generation with diffusion models, 2022.
641
1, 2
642
[16] Ziqi Huang, Yinan He, Jiashuo Yu, Fan Zhang,
643
Chenyang Si, Yuming Jiang, Yuanhan Zhang, Tianx-
644
ing Wu, Qingyang Jin, Nattapol Chanpaisit, et al.
645
Vbench: Comprehensive benchmark suite for video
646
generative models. In Proceedings of the IEEE/CVF
647
Conference on Computer Vision and Pattern Recogni-
648
tion, pp. 21807–21818, 2024. 3, 7
649
[20] Kumara Kahatapitiya, Haozhe Liu, Sen He, Ding Liu,
650
Menglin Jia, Chenyang Zhang, Michael S Ryoo, and
651
Tian Xie.
Adaptive caching for faster video gen-
652
eration with diffusion transformers.
arXiv preprint
653
arXiv:2411.02397, 2024.
654
[21] Dongjun Kim, Chieh-Hsin Lai, Wei-Hsiang Liao,
655
Naoki Murata, Yuhta Takida, Toshimitsu Uesaka,
656
Yutong He, Yuki Mitsufuji, and Stefano Ermon.
657
Consistency trajectory models:
Learning probabil-
658
ity flow ode trajectory of diffusion.
arXiv preprint
659
arXiv:2310.02279, 2023.
660
[17] Ruihuang Li, Caijin Zhou, Shoujian Zheng, Jianx-
661
iang Lu, Jiabin Huang, Comi Chen, Junshu Tang,
662
Guangzheng Xu, Jiale Tao, Hongmei Wang, et al.
663
Hunyuan-game: Industrial-grade intelligent game cre-
664
ation model. arXiv preprint arXiv:2505.14135, 2025.
665
1
666
[18] Zhen Li, Chuanhao Li, Xiaofeng Mao, Shaoheng
667
Lin, Ming Li, Shitian Zhao, Zhaopan Xu, Xinyue Li,
668
Yukang Feng, Jianwen Sun, et al.
Sekai: A video
669
dataset towards world exploration.
arXiv preprint
670
arXiv:2506.15675, 2025. 3
671
[24] Zhengqi Li, Richard Tucker, Forrester Cole, Qianqian
672
Wang, Linyi Jin, Vickie Ye, Angjoo Kanazawa, Alek-
673
sander Holynski, and Noah Snavely. Megasam: Accu-
674
rate, fast and robust structure and motion from casual
675
dynamic videos. In Proceedings of the Computer Vi-
676
sion and Pattern Recognition Conference, pp. 10486–
677
10496, 2025.
678
[25] Feng Liu, Shiwei Zhang, Xiaofeng Wang, Yujie Wei,
679
Haonan Qiu, Yuzhong Zhao, Yingya Zhang, Qixi-
680
ang Ye, and Fang Wan.
Timestep embedding tells:
681
It’s time to cache for video diffusion model. arXiv
682
preprint arXiv:2411.19108, 2024.
683
[19] Xingchao Liu, Chengyue Gong, and Qiang Liu.
684
Flow straight and fast:
Learning to generate and
685
transfer data with rectified flow.
arXiv preprint
686
arXiv:2209.03003, 2022. 5
687
[27] Zheng Liu and Lisong Wang. A diffusion model based
688
quality enhancement method for HEVC compressed
689
video, 2023.
690
[28] Andreas Lugmayr, Martin Danelljan, Andres Romero,
691
Fisher Yu, Radu Timofte, and Luc Van Gool.
Re-
692
paint: Inpainting using denoising diffusion probabilis-
693
tic models. In Proceedings of the IEEE/CVF confer-
694
ence on computer vision and pattern recognition, pp.
695
11461–11471, 2022.
696
[29] Yang Luo, Xuanlei Zhao, Mengzhao Chen, Kaipeng
697
Zhang, Wenqi Shao, Kai Wang, Zhangyang Wang, and
698
Yang You. Enhance-A-Video: Better generated video
699
for free, 2025.
700
[20] Zhaoitem Ma, Yufei Liu, Lin Geng, Jiaxin Liu, Yao-
701
hua Tang, Ming Lu, Xinyuan Chen, Jingwen He, Zi-
702
long Huang, Fan Wen, Ping Li, Deliang Fan, Sitong
703
Su, Kai Li, Can Wang, ShiFeng Zhang, Min Dou,
704
Xiaoyi Dong, JiaLUnLiu, Boqin He, Yong He, Yang
705
Song, Haibo E, Gang Yue, Yaokun Liu, Yixuan Liu,
706
Songcen Xu, Shaoshuai Shi, Tao An, Chao Yang, Lin
707
Cui, Libo Zhang, Dit-Yan Yeung, Yong Dou, Yujun
708
Shen, Yu Qiao, and Tat-Seng Chua. Hunyuanvideo: A
709
systematic framework for large video generative mod-
710
els, 2024. 1, 2
711
[31] Xiaofeng Mao, Zhengkai Jiang, Fu-Yun Wang, Wen-
712
bing Zhu, Jiangning Zhang, Hao Chen, Mingmin Chi,
713
and Yabiao Wang. Osv: One step is enough for high-
714
quality image to video generation.
arXiv preprint
715
arXiv:2409.11367, 2024.
716
[32] Xiaofeng Mao, Zhengkai Jiang, Qilin Wang, Chen-
717
can Fu, Jiangning Zhang, Jiafu Wu, Yabiao Wang,
718
Chengjie Wang, Wei Li, and Mingmin Chi.
Mdt-
719
a2g: Exploring masked diffusion transformers for co-
720
speech gesture generation. In Proceedings of the 32nd
721
ACM International Conference on Multimedia, pp.
722
3266–3274, 2024.
723
[33] Xiaofeng Mao,
Zhengkai Jiang,
Fu-Yun Wang,
724
Jiangning Zhang, Hao Chen, Mingmin Chi, Yabiao
725
Wang, and Wenhan Luo. Osv: One step is enough for
726
high-quality image to video generation. In Proceed-
727
ings of the Computer Vision and Pattern Recognition
728
Conference, pp. 12585–12594, 2025.
729
[22] Prem Nagrath, Nareddy Reddy, Jian Ren, Robin key-
730
Value, Saad Nadeem, Meng Li, Ser-Nam Lim, Chao
731
Liu, Guttu TG, Rama Chellappa, and Ajinkya Kale.
732
10
REDACTED

## Page 11

Mochi-diffusion-xl:
An efficient model for high-
733
resolution video generation, 2024. 1, 2
734
[35] Alec Radford, Jong Wook Kim, Chris Hallacy, Aditya
735
Ramesh, Gabriel Goh, Sandhini Agarwal, Girish Sas-
736
try, Amanda Askell, Pamela Mishkin, Jack Clark,
737
et al. Learning transferable visual models from natural
738
language supervision. In International conference on
739
machine learning, pp. 8748–8763. PmLR, 2021.
740
[36] Robin
Rombach,
Andreas
Blattmann,
Dominik
741
Lorenz, Patrick Esser, and Bj¨orn Ommer.
High-
742
resolution image synthesis with latent diffusion mod-
743
els. In Proceedings of the IEEE/CVF conference on
744
computer vision and pattern recognition, pp. 10684–
745
10695, 2022.
746
[27] Uriel Singer, Adam Polyak, Thomas Hayes, Xi Yin,
747
Jie An, Songyang Zhang, Qiyuan Hu, Harry Yang,
748
Oron Ashual, Oran Gafni, Devi Parikh, Sonal Gupta,
749
and Yaniv Taigman.
Make-a-video: Text-to-video
750
generation without text-video data. In International
751
Conference on Learning Representations (ICLR),
752
2023. 1, 2
753
[28] Jascha Sohl-Dickstein, Eric A. Weiss, Niru Mah-
754
eswaranathan, and Surya Ganguli.
Deep unsuper-
755
vised learning using nonequilibrium thermodynamics,
756
2015. 2
757
[39] Yang Song, Prafulla Dhariwal, Mark Chen, and Ilya
758
Sutskever. Consistency models. 2023.
759
[29] The Step-Video-T2V Team.
Step-Video-T2V tech-
760
nical report: The practice, challenges, and future of
761
video foundation model, 2025. 1, 2
762
[41] C´edric Villani et al. Optimal transport: old and new,
763
volume 338. Springer, 2009.
764
[31] Team Wan, Ang Wang, Baole Ai, Bin Wen, Chaojie
765
Mao, Chen-Wei Xie, Di Chen, Feiwu Yu, Haiming
766
Zhao, Jianxiao Yang, et al. Wan: Open and advanced
767
large-scale video generative models. arXiv preprint
768
arXiv:2503.20314, 2025. 3, 4
769
[43] Fu-Yun Wang, Zhaoyang Huang, Weikang Bian, Xi-
770
aoyu Shi, Keqiang Sun, Guanglu Song, Yu Liu, and
771
Hongsheng Li.
Animatelcm: Computation-efficient
772
personalized style video generation without personal-
773
ized video data. In SIGGRAPH Asia 2024 Technical
774
Communications, pp. 1–5. 2024.
775
[44] Fu-Yun
Wang,
Zhaoyang
Huang,
Xiaoyu
Shi,
776
Weikang Bian, Guanglu Song, Yu Liu, and Hong-
777
sheng Li.
Animatelcm:
Accelerating the anima-
778
tion of personalized diffusion models and adapters
779
with decoupled consistency learning. arXiv preprint
780
arXiv:2402.00769, 2024.
781
[45] Fu-Yun Wang, Ling Yang, Zhaoyang Huang, Mengdi
782
Wang, and Hongsheng Li.
Rectified diffusion:
783
Straightness is not your need in rectified flow. arXiv
784
preprint arXiv:2410.07303, 2024.
785
[46] Fu-Yun Wang, Zhaoyang Huang, Alexander Bergman,
786
Dazhong Shen, Peng Gao, Michael Lingelbach, Ke-
787
qiang Sun, Weikang Bian, Guanglu Song, Yu Liu,
788
et al. Phased consistency models. Advances in Neu-
789
ral Information Processing Systems, 37:83951–84009,
790
2025.
791
[47] Xiang Wang, Shiwei Zhang, Han Zhang, Yu Liu,
792
Yingya Zhang, Changxin Gao, and Nong Sang. Vide-
793
olcm: Video latent consistency model. arXiv preprint
794
arXiv:2312.09109, 2023.
795
[48] Yinhuai Wang, Jiwen Yu, and Jian Zhang. Zero-shot
796
image restoration using denoising diffusion null-space
797
model. arXiv preprint arXiv:2212.00490, 2022.
798
[32] Zhouxia Wang, Ziyang Yuan, Xintao Wang, Tianshui
799
Chen, Menghan Xia, Ping Luo, and Ying Shan. Mo-
800
tionCtrl: A unified and flexible motion controller for
801
video generation, 2023. 2
802
[33] Wayve Technologies.
GAIA-1:
A Generative
803
AI Model for Autonomous Driving.
https :
804
//wayve.com/blog/introducing-gaia1-
805
generative-ai-model-driving/, 2023. Ac-
806
cessed: May 20, 2025. 2
807
[51] Junhao Xia, Shiyuan Yang, Hongbo Zhao, Xinyuan
808
Chen, Di Zhang, Yake Wei, Ceyuan Yang, Yujun
809
Shen, and Di Liu.
DAPE: Dual-stage parameter-
810
efficient fine-tuning for consistent video editing with
811
diffusion models, 2025.
812
[34] Zeqi Xiao, Yushi Lan, Yifan Zhou, Wenqi Ouyang,
813
Shuai Yang,
Yanhong Zeng,
and Xingang Pan.
814
WORLDMEM: Long-term consistent world simula-
815
tion with memory, 2025. 1, 2, 5
816
[35] Shiyuan Yang, Liang Hou, Haibin Huang, Chongyang
817
Ma, Pengfei Wan, Di Zhang, Xiaodong Chen, and Jing
818
Liao. Direct-a-Video: Customized video generation
819
with user-directed camera movement and object mo-
820
tion. arXiv preprint arXiv:2402.03162, 2024. 2
821
[54] Yunlong Yuan, Yuanfan Guo, Chunwei Wang, Wei
822
Zhang, Hang Xu, and Li Zhang. FreqPrior: Improving
823
video diffusion models with frequency filtering gaus-
824
sian noise. In International Conference on Learning
825
Representations (ICLR), 2025.
826
[38] Lvmin Zhang and Maneesh Agrawala.
Packing in-
827
put frame context in next-frame prediction models for
828
video generation. arXiv preprint arXiv:2504.12626,
829
2025. 2, 5
830
[40] Yifan Zhang, Chunli Peng, Boyang Wang, Puyi Wang,
831
Qingcheng Zhu, Zedong Gao, Eric Li, Yang Liu,
832
and Yahui Zhou.
Matrix-game: Interactive world
833
foundation model. arXiv preprint, 2025. Technical
834
report, https://github.com/SkyworkAI/
835
Matrix-Game/raw/main/assets/report.
836
pdf. Accessed: May 20, 2025. (Year listed as 2025
837
11
REDACTED

## Page 12

in some project BibTeX, but content available 2024 or
838
earlier.). 1, 2
839
[39] Yucan Zhang, Zixu Zhang, Ceyuan Yang, Yuming Liu,
840
Zhaowei Chen, Shiliang Pu, Yaxiong Wang, Yujun
841
Shen, Yu Qiao, and Yuliang Liu. CameraCtrl II: Dy-
842
namic scene exploration via camera-controlled video
843
diffusion models, 2024. 2
844
[58] Pengfei Zhou, Jie Xia, Xiaopeng Peng, Wangbo Zhao,
845
Zilong Ye, Zekai Li, Suorong Yang, Jiadong Pan,
846
Yuanxiang Chen, Ziqiao Wang, et al. Neural-driven
847
image editing.
arXiv preprint arXiv:2507.05397,
848
2025.
849
[59] Chang Zou, Xuyang Liu, Ting Liu, Siteng Huang,
850
and Linfeng Zhang. Accelerating diffusion transform-
851
ers with token-wise feature caching. arXiv preprint
852
arXiv:2410.05317, 2024.
853
12
REDACTED

## Figures

![figure_1](figures/figure_1.png)
*Figure 1. Our Yume1.5 framework supports three interactive generation modes: text-to-world generation from descriptions, image-to- world generation from static images, and text-based event editing. All modes are controlled through continuous keyboard inputs for person and camera movements, enabling autoregressive generation of explorable and persistent virtual worlds. We have included demo videos in the supplementary materials.*

![figure_2](figures/figure_2.png)
*Figure 2. An example of re-annotating the dataset. The original and new captions are used for T2V and I2V training, respectively.*

![figure_3](figures/figure_3.png)
*Figure 3. Core components of Yume1.5. (a) DiT Block with linear attention for efficient feature fusion. (b) Training pipeline with decomposed event and action descriptions. (c) Adaptive history tokens downsampling with varying compression rates based on temporal distance. (d) Chunk-based autoregressive inference with dual-compression memory management.*

![figure_4](figures/figure_4.png)
*Figure 4. Long-form video generation method.*

![figure_5](figures/figure_5.png)
*Figure 5. Aesthetic Score Dynamics in Long-video Generation.*

![figure_6](figures/figure_6.png)
*Figure 6. Image Quality Dynamics in Long-video Generation.*

![figure_7](figures/figure_7.png)
*Figure 7. Speed Comparison of TSCM, Spatial Compression and Full Context Input. The test resolution is 704×1280.*

![figure_8](figures/figure_8.png)
*Figure 8. Qualitative generation results. All tests were conducted at a resolution of 544×960, with Yume1.5 using 4 sampling steps while all other methods employed 50 sampling steps.*
