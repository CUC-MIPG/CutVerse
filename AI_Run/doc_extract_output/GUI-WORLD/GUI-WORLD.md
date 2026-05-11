# GUI-WORLD

Source: `C:\Users\13700\Desktop\Agent\AI_Run\.cache\s3_files\projects\7ad9ae0e-6b6c-421f-9c54-c1611c86da90\uploads\GUI-WORLD.pdf`
Total pages: 52

## Page 1

GUI-WORLD: A Dataset for GUI-oriented
Multimodal LLM-based Agents
Dongping Chen1∗†, Yue Huang2∗, Siyuan Wu1∗, Jingyu Tang1∗, Liuyi Chen1,
Yilin Bai1, Zhigang He1, Chenlong Wang1, Huichi Zhou1, Yiqiang Li1,
Tianshuo Zhou1, Yue Yu1, Chujie Gao1, Qihui Zhang1, Yi Gui1, Zhen Li1,
Yao Wan1†, Pan Zhou1, Jianfeng Gao3, Lichao Sun4
1Huazhong University of Science and Technology
2University of Notre Dame
3Microsoft Research
4Lehigh University
{dongpingchen0612, yaowan1992}@gmail.com
Abstract
Recently, Multimodal Large Language Models (MLLMs) have been used as agents
to control keyboard and mouse inputs by directly perceiving the Graphical User
Interface (GUI) and generating corresponding code. However, current agents
primarily exhibit excellent understanding capabilities in static environments and
are predominantly applied in relatively simple domains, such as Web or mobile
interfaces. We argue that a robust GUI agent should be capable of perceiving
temporal information on the GUI, including dynamic Web content and multi-step
tasks. Additionally, it should possess a comprehensive understanding of various
GUI scenarios, including desktop software and multi-window interactions. To this
end, this paper introduces a new dataset, termed GUI-WORLD, which features
meticulously crafted Human-MLLM annotations, extensively covering six GUI
scenarios and eight types of GUI-oriented questions in three formats. We evaluate
the capabilities of current state-of-the-art MLLMs, including ImageLLMs and
VideoLLMs, in understanding various types of GUI content, especially dynamic
and sequential content. Our findings reveal that ImageLLMs struggle with dynamic
GUI content without manually annotated keyframes or operation history. On the
other hand, VideoLLMs fall short in all GUI-oriented tasks given the sparse GUI
video dataset. Based on GUI-WORLD, we take the initial step of leveraging a
fine-tuned VideoLLM as a GUI agent, demonstrating an improved understanding
of various GUI tasks. However, due to the limitations in the performance of base
LLMs, we conclude that using VideoLLMs as GUI agents remains a significant
challenge. We believe our work provides valuable insights for future research in
dynamic GUI content understanding. The code and dataset are publicly available
at our project homepage: https://gui-world.github.io/.
1
Introduction
Multimodal Large Language Models (MLLMs), such as GPT-4V(ision) [1] and LLaVA [2], have
significantly contributed to the development of the visual-text domain [3]. These models bring forth
innovative solutions and paradigms for traditional visual tasks, including visual reasoning [4], medical
image interpretation [5, 6], and applications in embodied agents [7]. One particularly promising area
is Graphical User Interface (GUI) understanding, which holds significant potential for real-world
applications, such as webpage comprehension [8, 9] and navigation by GUI agents [10–12]. The key
*Equal contribution.
†Corresponding authors.
Preprint. Under review.
arXiv:2406.10819v1  [cs.CV]  16 Jun 2024

## Page 2

Figure 1: GUI-WORLD: a comprehensive dataset for GUI understanding, holding significant potential
for real-world applications. All screenshots appeared are selected in our dataset.
           Software
        Website
XR  
Multi      
IOS      
          Android
2.4
2.8
3.2
3.6
(a) Image LLMs
Gemini-Pro-1.5
GPT-4V
GPT-4o
Qwen-VL-Max
           Software
        Website
XR  
Multi      
IOS      
          Android
1.2
2.0
2.8
(b) Video LLMs
ChatUnivi
Minigpt4Video
VideoChat2
GUI-Vid
           Software
        Website
XR  
Multi      
IOS      
          Android
2.8
3.2
3.6
(c) Different Methods
Random
Extract
Human
D.C.
C.C
H.+D.C.
Figure 2: Comparative performance of different MLLMs in six scenarios of GUI-WORLD. (a)
Performance of four mainstream Image LLMs. (b) Performance of three Video LLMs and our
GUI-Vid. (c) Performance among six methods. See subsection 4.2 for more details.
challenges of GUI understanding are twofold: effective GUI agents are expected to (1) possess a deep
understanding of GUI elements, including webpage icons, text identified through Optical Character
Recognition (OCR), and page layouts, and (2) exhibit an exceptional ability to follow instructions
within GUI contexts, such as conducting searches through search engines.
Despite significant progress, as illustrated in Table 1, existing works suffer from the following
limitations: (1) Most studies predominantly focus on the static features of GUI scenarios, neglecting
the need for MLLMs to effectively process sequential information and dynamic operations. For
instance, an agent’s task performance can be disrupted by unexpected elements such as pop-up
advertisements, underscoring a gap in handling dynamic sequential tasks. (2) Current research
is typically restricted to Web-based environments, which limits the models’ generalization and
robustness. For instance, GUI agents may need to operate across diverse platforms such as Windows,
macOS, Linux, iOS, Android, and XR environments. Additionally, operations may sometimes
involve multiple windows. Therefore, expanding the scope of research to encompass these varied
environments will enhance the adaptability and effectiveness of GUI agents.
To mitigate these gaps, this paper introduces GUI-WORLD, a comprehensive dataset containing over
12,000 GUI videos, specifically designed to evaluate and enhance the capabilities of GUI agents.
This dataset encompasses a wide range of GUI scenarios, including popular websites, desktop and
mobile applications across various operating systems, multi-window interactions, as well as XR
environments. The data collection process involves sourcing GUI videos from screen recordings and
instructional videos on YouTube. Subsequently, we utilize an Human-MLLM collaborative approach
to generate a diverse set of questions and instructions and finally construct GUI-WORLD.
Likewise, we also establish a comprehensive benchmark for GUI understanding, which encompasses
seven mainstream MLLMs, three keyframe selection strategies, six GUI scenarios, and a diverse
array of queries in multiple-choice, free-form, and conversational formats, aiming to provide a
thorough evaluation of the MLLMs’ GUI-oriented capabilities. As shown in Figure 2, the assessment
results indicate that most MLLMs struggle with GUI-WORLD, highlighting their limited dynamic
understanding of graphical interfaces and underscoring the need for further enhancement.
2

## Page 3

Table 1: Comparison of GUI datasets. ‘Sem.’: semantic instruction level, ‘VL’: Vision-Language,
‘Seq.’: Tasks for sequential images, ‘Cro.’: Cross-app or multi-window tasks, ‘Dyn.’: Tasks for
dynamic GUI content.
Dataset
Size
Sem. VL Video
Env Type
Task Coverage
Task
Web. Mob. Desk. XR Seq. Cro. Dyn.
Rico [13]
72,219 Low ✔
✔
✘
✔
✘
✘
✔
✔
✘
UI Code/Layout Generation
MetaGUI [14]
1,125
Low ✔
✘
✘
✔
✘
✘
✔
✘
✘
Mobile Navigation
UGIF [15]
523
High ✔
✘
✘
✔
✘
✘
✔
✘
✘
UI Grounded Instruction Following
AITW [16]
715,142 High ✔
✘
✘
✔
✘
✘
✔
✔
✘
GUI Understanding
Ferret-UI [17]
123,702 Low ✔
✘
✘
✔
✘
✘
✘
✘
✘
UI Grounding & Understanding
MiniWoB++ [18]
100
Low ✔
✘
✔
✘
✘
✘
✘
✘
✘
Web Navigation
WebArena [19]
812
Low ✔
✘
✔
✘
✘
✘
✔
✘
✘
Web Navigation
Mind2Web [20]
2,350
Both ✔
✔
✔
✘
✘
✘
✔
✘
✘
Web Navigation
OmniAct [21]
9,802
Low ✔
✘
✔
✘
✔
✘
✔
✘
✘
Code Generation
MMINA [22]
1,050
Low ✔
✘
✔
✘
✘
✘
✔
✔
✘
Web Navigation
AgentStudio [23]
304
High ✔
✘
✔
✘
✔
✘
✔
✔
✘
General Control
OSWorld [24]
369
High ✔
✘
✔
✘
✔
✘
✔
✔
✘
General Control
GUI-WORLD
(Ours)
12,379 Both ✔
✔
✔
✔
✔
✔
✔
✔
✔
GUI Understanding
Instruction Following
Leveraging this dataset, we take the first step of fine-tuning a Video GUI Agent proficient in dynamic
and sequential GUI tasks, which results in significant improvements in the general capabilities of GUI
agents, thereby demonstrating the utility and effectiveness of GUI-WORLD. Additionally, we delve
into discussing various factors critical to GUI understanding, including the integration of textual
information, the number of keyframes, and image resolutions.
Overall, the key contributions of this paper are three-fold:
▷A New Dataset. We propose GUI-WORLD, a comprehensive GUI dataset comprising over 12,000
videos specifically designed to assess and improve the GUI understanding capabilities of MLLMs,
spanning a range of categories and scenarios, including desktop, mobile, and extended reality (XR),
and representing the first GUI-oriented instruction-tuning dataset in the video domain.
▷A Novel Model. Based on GUI-WORLD, we propose GUI-Vid, a GUI-oriented VideoLLM
with enhanced capabilities to handle various and complex GUI tasks. GUI-Vid shows a significant
improvement on the benchmark and achieves results comparable to the top-performing models.
▷Comprehensive Experiments and Valuable Insights. Our experiments indicate that most existing
MLLMs continue to face challenges with GUI-oriented tasks, particularly in sequential and dynamic
GUI content. Empirical findings suggest that improvements in vision perception, along with an
increase in the number of keyframes and higher resolution, can boost performance in GUI-oriented
tasks, thereby paving the way for the future of GUI agents.
2
GUI-WORLD: A Comprehensive Dataset for GUI Understanding
2.1
Overview
We introduce GUI-WORLD, a comprehensive dataset covering six GUI scenarios including video,
human-annotated keyframes, as well as detailed captions and diverse types of QA produced by
our data curation framework, aiming at benchmarking and enhancing the general GUI-oriented
capabilities. These GUI scenarios encompass desktop operating systems (e.g., macOS, Windows) and
mobile platforms (e.g., Android and iOS), websites, software, and even extended-range technologies
(XR) (e.g., GUI in Apple Vision Pro [25]). Discussion for each scenario is in subsection A.1.
Figure 3: An overview construction pipeline of GUI-WORLD.
3

## Page 4

Table 2: The statistics of GUI-WORLD. For Android, we select videos from Rico [13] and randomly
sample 10 frames. Avg. Frame refers to the average number of frames in each keyframe, and Avg.
Anno. refers to the average number of manually annotated user actions in each keyframe.
Category
Total Videos
Free-form
MCQA
Conversation
Total Frame. (Avg.)
Avg. Anno.
Software
4,720
27,840
9,440
9,440
23,520 (4.983)
7.558
Website
2,499
14,994
4,998
4,998
15,371 (6.151)
6.862
IOS
492
2,952
984
984
2,194 (4.459)
7.067
Multi
475
2,850
950
950
2,507 (5.277)
7.197
XR
393
2,358
786
786
1,584 (4.030)
10.970
Android
3,800
15,199
7,600
7,600
38,000 (10.000)
-
Summary
12,379
76,673
24,758
24,758
83,176 (6.719)
7.463
IOS
XR
Multi
Software
Website
0
10
20
30
40
Keyframes
IOS
Multi
XR
Android Software Website
0
25
50
75
100
125
150
Video length
0
10
20
30
40
50
0.00
0.05
0.10
Question
Sequential
Prediction
Conversation 1
Conversation 2
Static
0
50
100
150
200
0.00
0.01
0.02
0.03
Answer
Sequential
Prediction
Conversation 1
Conversation 2
Static
Figure 4: Left: Distribution of the number of keyframes and video lengths. Right: Length distribution
for each type of question and its golden answer.
As illustrated in Figure 3, the development of GUI-WORLD is structured around a two-stage process.
Details regarding video and query statistics are provided in Table 2, which includes distributions of
the number of keyframes, video lengths, and the lengths of queries and their corresponding golden
answers, as displayed in Figure 4. Refer to Figure 5 and Appendix F for case study.
2.2
GUI Video Collection and Keyframe Annotation Process
We describe the pipeline for collecting screen recordings from student workers and GUI-related
instructional videos from YouTube for GUI-WORLD and the procedures followed to convert these
videos into keyframe sequences.
A significant portion of our video data is derived from screen recordings executed by student workers,
which can directly reflect real-life GUI usage scenarios. A typical video collection scenario involves
assigning a student worker a specific software task. The student begins by familiarizing themselves
with the software, followed by recording a series of operations in a short video clip, such as “Sign
up”, “Sign in”, “Create a New Page”, and “Invite Other Collaborators” in the software “Notion1”.
Despite the high fidelity of these manually recorded videos, we encounter several challenges: (1)
Student workers often require substantial time to acquaint themselves with professional software
(e.g., MATLAB, Adobe After Effects (Ae)), which can hinder the progress of data collection. (2)
The videos may lack comprehensiveness, typically capturing only commonly used operations and
overlooking rarer functions crucial for dataset completeness. To address these issues, we also source
videos from social media platforms that host a diverse array of GUI-related content. Specifically, we
download tutorial videos from YouTube—given its prevalence as a video-sharing platform—because
they richly detail various GUI operations. These videos are then segmented into shorter clips, each
representing a distinct sequence of operations.
The subsequent step involves annotating these video clips with keyframes and textual descriptions of
each keyframe using custom-designed annotation software. Although several algorithms exist for
keyframe extraction [26–29], they typically underperform with GUI videos where changes between
frames might be minimal (e.g., a slight movement in the mouse cursor). To ensure high-quality
datasets, we therefore perform manual extraction of these keyframes. Each keyframe is meticulously
annotated to include details such as the operation performed, the purpose between two keyframes, the
software or website used, mouse actions (e.g., scroll, click), and keyboard inputs (e.g., copy (Ctrl +
C), paste (Ctrl + V), specific input). We detail our annotation process in subsection A.3.
1https://www.notion.so/
4

## Page 5

Static
Which web browser is
used and which website is
prominently featured be-
fore search for ’office’?
Sequential
After moving the Steam
window to the center, what
did the user do next in the
Edge browser?
Prediction
What would be the likely
next action the user per-
forms after searching for
’office’ on Bing?
Conversation
• User 1: Can you minimize the OBS
for a better view of the browser?
• Assistant 1: Certainly, the OBS appli-
cation has been minimized, providing
a clear view of the Edge browser.
• User 2: Great, now can you search for
Microsoft Office in the Edge browser?
• Assistant 2: Of course, a new tab has
been opened in the Edge browser · · ·
The Bing search results for ’office’ are
now displayed.
Reasoning
If the user needs to record gameplay footage
next, which application should they interact
with and what would be their first step?
• A. They should open the Steam application
and click on the ’STORE’ tab.
• B. They should open the Edge browser and
search for ’game recording software’.
• C. They should reopen the OBS application
and click on the ’Start Recording’ button.
• D. They should access the Windows Start
menu and search for the ’Camera’ app.
Figure 5: An example in multi-window GUI scene as a case study.
2.3
GUI Tasks Generation from Human-MLLM Collaboration
Drawing insights from prior research [30–34], we develop a Human-MLLM collaboration pipeline to
annotate captions and diverse types of QA specifically tailored for GUI comprehension. The process
involves inputting an instructional prompt, a comprehensive description, key information (e.g., system
or application), and a sequence of human-annotated keyframes into GPT-4V. As depicted in Table 3,
GUI-WORLD features an array of question types, as detailed in follows:
▷Detailed and Summarized Captioning: This task challenges basic GUI knowledge and multimodal
perception, also addressing the deficiency of detailed GUI content in video-caption pairs. Initially,
GPT-4V generates two distinct descriptions for each video: one concentrating on fine-grained details
and the other on the overall image sequences. Furthermore, GPT-4V provides a succinct summary,
highlighting core operations and overarching objectives in the video.
▷Static GUI Content: This task challenges MLLM with textual, layout, and iconographic analysis
of static GUI content. We instruct GPT-4V to generate free-form queries with a golden answer
concerning static GUI elements or specific scenes that recur in more than two keyframes, ensuring
their consistent presence in the video. Additionally, GPT-4V also crafts QA pairs that evaluate
inferential skills in static content, focusing on interrelations among icons or textual information.
▷Dynamic and Sequential GUI Content: This task concentrates on temporal content in GUI
video, such as dynamically changing interfaces, and aims to elucidate the sequential information and
reasoning chains within GUI content. We direct GPT-4V to identify consistently changing elements to
create queries for dynamic content. Moreover, predictive tasks are formulated on order and temporal
relation in provided sequential images, challenging agents to anticipate future events or states.
5

## Page 6

Table 3: Examples of diverse question types in GUI-WORLD.
T.
Question
Examples
Caption
Detailed
Q: Please provide a detailed description of what occurs throughout these sequential GUI images.
Description
A: The video shows a user taking the 16 Personalities test on a Windows desktop using the Edge browser...
Summarized
Q: Write a clear description of the video, make sure the key features are well covered.
Caption
A: Creating a new IT team in Todoist by selecting industry, job function, role, team size, and inviting members.
Static
Layout,
Q: What related searches are suggested on the right side of the Bing results for ’emnlp 2024’?
Icon Retrieval
A: The suggested related searches shown include ’emnlp 2024 miami’, ’eacl 2024 call for papers’...
Textual
Q: What is the estimated time to complete the content for Week 2 of the course?
Retrieval
A: The estimated time to complete the content for Week 2 of the course is 1 hour...
Interrelations
Q: What is the name of the browser and the tab where the user performs the product search?
in GUI Content
A: The browser is Microsoft Edge, and the user performs the product search in the eBay tab.
Dynamic
Content
Q: What specific action does the user take after turning their head to the left to view the left side of the page?
Retrieval
A: After turning their head to the left to view the left side of the page, the user performs...
Prediction
Q: Given the mouse is over ’Add NeurIPS 2024 DB Track Submission,’ what’s the likely next step?
A: It would be to click on the ’Add NeurIPS 2024 Datasets and Benchmarks Track Submission’ button...
Sequential
Q: Scrolls down from the ’Moon Gravity’, which of the following cheats? A. Change Weather B. Skyfall ...
Reasoning
A: [[B]]
In the last stage, human annotators will follow the guideline in subsection A.3 and carefully review
the entire video and MLLM-generated QA pairs to correct inaccuracies and hallucinations, as well as
supplement information for both questions and answers to make these tasks more challenging.
3
Progressive Enhancement on GUI Perception Ability
We introduce our strategy to enhance the GUI-oriented capabilities of current MLLMs on both static
and dynamic GUI content. Inspired by previous studies [9, 35], we structure our methodology into
two distinct fine-tuning stages, as illustrated in Figure 6. Initially, we fine-tune the MLLM on simpler
tasks, such as description queries and captioning exercises, to instill a basic understanding of GUI
elements. Subsequently, building on this foundation, the second stage aims to augment the MLLM’s
proficiency with more complex and challenging tasks. Our fine-tuning is all based on the Supervised
Fine-Tuning (SFT): LSFT (πθ) = −E(x,y)∼D [log πθ(y | x)], where x is the input, y is LLMs’ output,
and πθ denotes the model parameters that need to be optimized.
Stage 1    Learning Preliminary for GUI Ability
Visual
Encoder
K/V
Linear
QFormer
LoRA
LLM
Q
 ❖detail description ❖ concise caption
❖ image sequence ❖ conversation
❖ static GUI element retrieval 
❖ reasoning over image sequence
Vision
Embedding
Stage 2    Mastering Advanced GUI Capability
Figure 6: An overview of our fine-tuning architecture, focusing on GUI content alignment and
instruction tuning.
Stage-1: Learning Preliminary for GUI Content.
The initial phase focuses on aligning GUI
content with a pre-trained vision encoder and a base LLM, utilizing GUI videos accompanied by
detailed descriptions and captions. This phase aims to embed a robust understanding of fundamental
GUI concepts and terminology within the MLLM. By engaging the model in basically captioning
various GUI components, the model learns to recognize and articulate the functionalities and visual
characteristics of these elements, thereby laying a solid groundwork for GUI knowledge.
Stage-2: Mastering Advanced GUI Capability.
Building on the foundational knowledge estab-
lished in Stage 1, the second stage focuses on advancing the MLLM’s proficiency in interacting
with GUI elements through more complex tasks. These tasks are designed to simulate real-world
scenarios that the MLLM might encounter in GUI environments, which include predicting based on
image sequences, engaging in conversations, retrieving both static and dynamic GUI elements, and
performing reasoning tasks.
As illustrated in Figure 6, We employ the two-stage training architecture utilizing VideoChat2
[35] as our foundational model. Initially, videos and images are encoded using the UMT-L visual
6

## Page 7

encoder [36]. Subsequently, a QFormer compresses visual tokens into a smaller set of query tokens.
Drawing inspiration from [37], we enhance the QFormer [38] by integrating instructions to enable it
to extract visual representations pertinent to the given instructions. Additionally, we apply low-rank
adaptation (LoRA [39]) to base LLM. This model is concurrently fine-tuned with the visual encoder
and QFormer using a Vision-grounded Text Generation (VTG) loss: LVTG(θ) = −E [log p(y|v; θ)],
where v represents the visual tokens derived from the QFormer, and y represents the text output
grounded in the visual context.
4
Experiments and Analysis
4.1
Experimental Setups
Models.
We conduct evaluations on four of the most robust image-based MLLMs: GPT-4V(ision)
[1], GPT-4o [40], Qwen-VL-Max [41], and Gemini-Pro-1.5 [42]. We benchmark on three keyframe
selection settings: (1) Random, where frames are sampled at fixed time intervals within a video; (2)
Extracted, with keyframes extracted using Katna2; and (3) Human, where keyframes are selected
by humans during the annotation process. For the Random and Extracted settings, we input 10
frames into each MLLM, while the Human setting uses an average of 6.719 frames, as detailed
in Table 2. Each model’s responses employ a three-step Chain-of-Thought (CoT) [43] process,
i.e., “Describe-Analyze-Answer”, to evaluate their peak performance. Additionally, we assessed
three advanced VideoLLMs—ChatUnivi [44], Minigpt4-video [45], and Videochat2 [46]—for their
performance on GUI content. For detailed experimental setups are referred to Appendix C.
Evaluation Metrics.
To assess free-form questions and multiple-round conversations, we utilize
the LLM-as-a-Judge methodology, which assigns a similarity score ranging from 1 to 5 between
MLLM’s response and a predefined golden answer, already validated by previous studies[47–49]. For
a comprehensive evaluation, we also provide BLEU [50] and BERTScore [51] in Appendix D. For
multiple-choice questions, we measure performance using accuracy as the primary evaluation metric.
Textual Information Integration.
To investigate the effectiveness of integrating image-caption
models to enlarge the context window for LLMs—typically employed in natural videos—and the
helpfulness of GUI history content in accomplishing GUI-oriented tasks, we implement three ex-
perimental settings: Detailed Caption, Concise Caption, and Vision + Detailed Caption. GPT-4V is
utilized to provide captions of these keyframes, integrating human annotators’ operational intents to
more accurately describe each frame, being validated in subsection A.3.
Keyframes and Resolution.
To explore the upper bound of GUI-oriented capabilities, particularly
in dynamic and sequential tasks, we conduct ablation studies focusing on the impact of the number
of keyframes and image resolutions. We vary the number of keyframes (8, 16) fed into GUI-Vid.
Additionally, we test the effect of different image resolutions on GPT-4o, using both low and high
settings, to further assess how resolution influences performance.
4.2
Empirical Results
Commercial ImageLLMs outperform Open-source VideoLLMs in Zero-shot Settings.
Com-
mercial ImageLLMs, notably GPT-4V and GPT-4o, consistently outperform open-source VideoLLMs
in zero-shot settings. As detailed in Table 4, GPT-4o exhibits superior performance across all GUI
scenarios in complex tasks, reflected in its high scores in both multiple-choice and free-form queries,
with an average of 84.8% and 3.573. Similarly, Gemini demonstrates strong capabilities in captioning
and descriptive tasks within software and iOS environments, scoring 2.836 and 2.936, respectively,
as shown in Table 13. Further analysis (Figure 7) reveals that GPT-4V excels in applications with
minimal textual content and simple layouts, such as TikTok, health apps, and GitHub. In contrast,
its performance drops in more intricate applications like Microsoft ToDo and XR software. As for
VideoLLMs, their significantly poorer performance is attributed to two main factors: their inability to
accurately interpret GUI content from user inputs and a lack of sufficient GUI-oriented pretraining,
which is evident from their inadequate performance in basic captioning and description tasks. See
Appendix D for BLEU and BERTScore, as well as detailed performance for complex tasks.
2https://github.com/keplerlab/katna
7

## Page 8

Table 4: The overall performance in six GUI scenarios for MACQ and Free-form queries. ‘D.C.’
means detailed caption, and ‘C.C.’ means concise caption. ‘R.’, ‘E.’, and ‘H.’ denote random-selected,
programmatic-selected, and human-selected keyframes, respectively. ‘MC’ means Multiple-Choice
QA and ‘Free’ represents the average score of all free-form and conversational queries.
Models
Setting
Software
Website
XR
Multi
IOS
Android
Avg.
MC
Free
MC
Free
MC
Free
MC
Free
MC
Free
MC
Free
MC
Free
ImageLLMs
Gemini-Pro-1.5
R.
81.7% 3.339 82.6% 3.452 81.2% 3.154 81.2% 2.959 82.0% 3.213 81.6% 3.220 81.7% 3.223
E.
78.5% 3.152 77.8% 3.215 80.8% 3.006 71.8% 2.777 79.3% 3.007 78.5% 3.168 77.8% 3.054
Qwen-VL-Max
R.
74.9% 2.676 76.9% 2.656 74.2% 2.469 68.8% 2.432 75.4% 2.779 73.7% 2.309 74.0% 2.553
E.
74.3% 2.624 75.8% 2.627 69.0% 2.499 64.8% 2.362 77.4% 2.659 65.8% 2.277 71.2% 2.508
H.
75.8% 2.651 75.5% 2.698 77.6% 2.373 66.9% 2.490 74.3% 2.633
-
-
74.0% 2.569
GPT-4V
R.
81.5% 3.589 80.9% 3.648 80.6% 3.200 75.0% 3.452 82.5% 3.614 78.3% 3.515 79.8% 3.503
E.
85.1% 3.407 80.1% 3.433 81.8% 2.892 81.9% 3.219 86.4% 3.427 79.9% 3.176 82.6% 3.259
H.
86.0% 3.520 79.8% 3.655 83.4% 3.265 76.9% 3.449 79.9% 3.453
-
-
81.2% 3.469
D.C.
85.0% 3.350 83.1% 3.380 82.3% 3.056 84.2% 3.358 81.6% 2.751 81.7% 3.427 83.0% 3.316
C.C
80.7% 3.028 72.2% 3.025 82.8% 2.809 81.3% 3.160 76.5% 2.868 76.4% 2.939 78.3% 2.971
H.+D.C. 82.5% 3.494 83.2% 3.682 85.9% 3.191 83.9% 3.617 80.9% 3.516 84.9% 3.758 83.5% 3.543
GPT-4o
H.
86.5% 3.644 83.3% 3.740 84.3% 3.285 81.1% 3.654 83.3% 3.558 90.0% 3.561 84.8% 3.573
VideoLLMs
ChatUnivi
-
28.4% 2.389 22.2% 2.349 20.6% 2.161 17.5% 2.275 22.6% 2.337 23.0% 2.390 22.4% 2.317
Minigpt4Video
-
18.9% 1.475 15.3% 1.520 16.3% 1.362 15.4% 1.457 20.1% 1.501 14.6% 1.342 16.8% 1.443
VideoChat2
-
45.5% 2.144 42.6% 2.221 44.0% 2.005 40.4% 2.222 40.2% 2.169 44.7% 2.119 42.9% 2.147
GUI-Vid
-
59.9% 2.847 54.1% 2.957 55.6% 2.764 52.9% 2.861 51.8% 2.773 53.4% 2.572 54.6% 2.796
Microsoft Teams
RStudio
github
windows system
Arxiv
weathernews
PiXimperfect
Grammarly
linkedin
Overleaf
weatherunderground
Facebook
eclipse
booking
Android Studio
tiktok
Xcode
Apple
Photoshop
Zoom
metoffice.gov.uk
OpenReview
Scratch
Todoist
telegram
safeway.ca
twitter-Website
Notion Calender
Microsoft ToDo
Docker
Health
settings
Mail
chrome
google account
coursera
Instagram
trip advisor
petfinder
maryland
excel
twitch
Khan Academy
16 personalities
bing
UIUC
Maps
UCSD
steam
PICO
edge
iTunes Store
udemy
App Store
Duolingo
word
riot games
vscode
 steam
Life360
Meta Quest
Books
Premium
twitter-XR
Apple Vision Pro
Arcade
desktop
control center
youtube-XR
photos
juno
Apple music
iMessage
shortcut
apple music
2.6
2.8
3.0
3.2
3.4
3.6
3.8
Score
IOS
Multi
Software
Website
XR
Figure 7: Fine-grained performance of GPT-4V in each software and website.
Performance Variate in Different GUI Scenarios and Applications.
GPT-4V (Figure 7) and
Gemini (Figure 16) excel in common scenarios such as mobile and website interfaces but show
marked deficiencies in more complex GUI environments like XR and multi-window interactions,
across both captioning and intricate tasks. This performance gap highlights a significant shortfall
in understanding environments where GUI elements are scattered and demand sophisticated inter-
pretation. It emphasizes the critical need for specialized benchmarks and datasets tailored to these
complex GUI scenarios, which is essential for enhancing the GUI-oriented capabilities of MLLMs,
paving the way for them to become truly reliable and high-performing general control agents.
Keyframe Selection is Important for GUI-oriented Tasks.
Across both basic tasks such as
captioning and more complex tasks like prediction and reasoning, significant variations are evident
among keyframe selection methods. As shown in Table 14 and Table 16, GPT-4V and Gemini signifi-
cantly benefit from using random-selected and human-selected keyframes, scoring approximately
0.2-0.3 points higher in both captioning and free-form tasks than those using programmatic extraction.
This suggests that traditional keyframe technologies, designed for natural videos, are less effective
for detecting essential GUI operations, particularly when subtle movements like mouse clicks and
dynamic changes are involved. Conversely, the difference in performance is relatively smaller in
Qwen-VL-Max, indicating that while keyframe selection methods are crucial for models proficient in
GUI content, they exert less influence on less capable models.
Dynamic GUI Tasks Continue to Challenge MLLMs.
In the fine-grained tasks depicted in Ta-
ble 5, GPT-4V and GPT-4o excel with static GUI content and prediction tasks over image sequences
but struggle with providing detailed descriptions for entire videos and dynamic GUI content. This
8

## Page 9

Table 5: Detailed scores for each tasks in Software scenarios. ‘Dyn.’ refers to queries on dynamic
GUI content, and ‘Pred.’ indicates prediction tasks.
Models
Setting
Caption
Complex Tasks
Conversation
Average
Concise
Detailed
Static
Dyn.
Pred.
Round 1
Round 2
ImageLLMs
Gemini-Pro-1.5
R.
3.659
2.837
2.969
2.822
3.450
3.608
3.845
3.339
E.
3.350
2.468
2.741
2.431
3.292
3.458
3.837
3.152
Qwen-VL-Max
R.
2.381
1.758
2.277
2.144
2.724
3.125
3.317
2.676
E.
2.459
1.693
2.143
1.954
2.742
3.174
3.298
2.624
H.
2.474
1.711
2.137
2.032
2.834
3.223
3.257
2.651
GPT-4V
R.
3.579
2.676
3.243
3.011
3.630
3.925
4.131
3.589
E.
3.141
2.301
2.927
2.627
3.541
3.844
4.103
3.407
H.
3.352
2.509
3.053
2.849
3.609
3.928
4.163
3.520
C.C.
3.454
2.547
1.818
2.335
3.577
3.521
3.884
3.028
D.C.
3.412
2.627
2.603
2.591
3.723
3.759
4.072
3.350
H.+D.C.
3.436
2.677
2.927
2.750
3.791
3.857
4.148
3.494
GPT-4o
H.
4.048
3.028
3.125
3.117
3.562
4.129
4.318
3.644
VideoLLMs
ChatUnivi
-
1.587
1.240
1.705
1.656
2.524
2.698
3.366
2.389
Minigpt4Video
-
1.246
1.073
1.249
1.235
1.675
1.494
1.719
1.475
VideoChat2
-
1.992
1.312
1.812
1.682
2.158
2.342
2.720
2.144
GUI-Vid
-
3.562
2.058
2.376
2.090
3.435
3.080
3.260
2.847
discrepancy is attributed to minor variations in GUI that significantly impact descriptions. Enhancing
the number of keyframes and the granularity of perception might mitigate these issues. Among
VideoLLMs, ChatUnivi excels in conversational tasks by effectively leveraging contextual nuances,
particularly in subsequent rounds, yet it underperforms in GUI-oriented captioning tasks. In contrast,
GUI-Vid demonstrates proficiency in sequential tasks but falls short in both captioning and static
content handling. This gap is linked to deficiencies in GUI-Vid’s pretraining, which lacked compre-
hensive GUI content crucial for effective vision-text alignment, as evidenced by its poor performance
in Table 13 and an instruction tuning process also failed to fully address these shortcomings.
Vision Perception is Important for Sequential GUI Tasks.
As demonstrated in Table 5, integrating
detailed textual information slightly outperforms purely vision-based inputs or detailed captions, akin
to a Chain of Thought (CoT) [43] setting. Surprisingly, GPT-4V excels in caption and prediction
tasks with just detailed captions, providing insights on enhancing specific GUI-oriented tasks through
additional textual information. However, it still falls short in more challenging tasks, such as retrieving
static or dynamic content. This underscores the critical role of visual perception in GUI environments,
where even minor changes can significantly impact outcomes.
Software
Website
XR
Multi
IOS
Android
Average
2.0
2.4
2.8
Score
Image+Video
Original
Stage1
Stage2
Software
Website
XR
Multi
IOS
Android
Average
2.0
2.4
2.8
Score
Only Video
Figure 8: Two stages of progressive
training enhance GUI ability.
Supreme Enhancement of GUI-Vid on Graphic-based In-
terface After Finetuned on GUI-WORLD.
As a pioneering
study in training VideoLLMs as screen agents, GUI-Vid sig-
nificantly outperforms the baseline model, showing an average
improvement of 30% across various tasks and GUI scenarios,
even surpassing the commercial ImageLLM, Qwen-VL-Max.
This enhancement is particularly notable in captioning and
prediction over image sequences, where GUI-Vid matches
the performance of GPT-4V and Gemini-Pro. As shown in
Figure 8, our two-stage progressive fintuning significantly en-
hances the performance in all GUI scenarios. Remarkably,
GUI-Vid scored 3.747 in caption tasks within the XR scenario,
highlighting its potential in XR applications and the high-quality annotations provided by our dataset.
However, in Multiple-Choice QA and Chatbot tasks, GUI-Vid still lags behind industry leaders like
GPT-4V and Gemini-Pro, a discrepancy likely due to the baseline LLM’s weaker performance and
the challenges of instruction-based fine-tuning.
Upper Bound of GUI-oriented Capability with More Keyframes and High Resolution.
As
depicted in Table 6, our two ablation studies during the fine-tuning phase demonstrate that utilizing
GUI image-text captioning data significantly enhances the model’s preliminary understanding of GUI
elements, outperforming training that relies solely on videos. Additionally, an increased number of
keyframes correlates with improved performance across various scenarios, notably in environments
featuring multiple windows and software applications. Further evidence from Table 7 reveals that
9

## Page 10

Table 6: The overall results for ablation study on GUI-Vid finetuning. F.K. and E.K. mean keyframes
during the finetuning and evaluation process respectively. I. means Image, and V. means Video.
Setting
F.K. E.K. Data
Software
Website
XR
Multi
IOS
Android
Avg.
I. V.
MC
Free
MC
Free
MC
Free
MC
Free
MC
Free
MC
Free
MC
Free
Baseline
-
8
-
- 45.5% 2.144 42.6% 2.221 44.0% 2.005 40.4% 2.222 40.2% 2.169 44.7% 2.119 42.9% 2.147
-
16
-
- 45.1% 2.144 41.8% 2.240 41.0% 2.007 40.7% 2.238 39.9% 2.138 44.7% 2.147 42.2% 2.154
GUI-Vid
8
8
✘✔58.3% 2.709 53.6% 2.817 62.2% 2.626 54.2% 2.627 53.1% 2.708 54.9% 2.501 56.0% 2.665
✔✔59.9% 2.856 54.1% 2.925 59.0% 2.751 52.1% 2.837 50.0% 2.756 54.0% 2.571 54.8% 2.782
16
✘✔59.0% 2.709 55.1% 2.821 62.8% 2.645 53.3% 2.624 55.5% 2.727 55.7% 2.501 56.9% 2.671
✔✔59.9% 2.847 54.1% 2.957 55.6% 2.764 52.9% 2.861 51.8% 2.772 53.4% 2.572 54.6% 2.796
Table 7: GPT-4o average performance in six GUI scenarios under low and high resolution.
Res.
Desc.
Conv.
Dyn.
Static
Caption
Average
Low
2.794
3.912
3.150
2.869
3.672
3.394
High
3.031
4.056
3.318
3.131
3.911
3.573
higher image resolutions substantially boost task performance, both basic and complex, for GPT-4o.
These findings underscore the potential for further developing a more robust GUI Agent.
5
Related Work
MLLM-based Agents for GUI.
Building upon the significant advancements in LLMs [52–55]
and advanced modality-mixing technologies [56, 57], groundbreaking MLLMs such as GPT-4V [1]
and Gemini-Pro [42], along with open-source MLLMs like the LLaVA-1.6 series [2, 58], CogVLM
[59], and Qwen-VL series [41], have shown outstanding performance across various tasks [60–
68]. Venturing beyond text and single image, several studies are now exploring the integration of
video modalities for tasks requiring dynamic or sequential visual content [44, 35, 69, 70]. In the
GUI domain, leveraging the robust vision perception capabilities of MLLMs, applications such as
WebAgents [8, 71, 23] and Mobile Agents [17, 12, 72] have gained popularity for handling everyday
tasks like navigation and VQA. Frontier research is also investigating the use of MLLMs as general
control agents, such as in playing computer games [73, 74] and serving as OS co-pilots [75, 24],
paving the way for more complex GUI operations.
GUI Benchmark & Dataset.
Building upon the foundational work of Rico [13], the first mobile
GUI video dataset, and AitW [16], which features 715k episodes of sequential images, research has
extensively covered mobile [14, 76, 77] and web GUI environments [78, 19, 79–81]. Mind2Web
[20] stands out in web-based datasets with over 2,000 tasks from 137 websites across 31 domains.
Advances continue into desktop GUIs with new toolkits [23], benchmarks [21, 82], and frameworks
[83, 84, 11]. Research on GUI also transfers from comprehending single images in a static workspace
[8] to sequential operations or multi-hop scenarios [24, 22], challenging the understanding and
operation capability of these powerful models.
6
Conclusion
In this paper, we have introduced GUI-WORLD, a comprehensive GUI-oriented dataset designed to
benchmark and enhance understanding of virtual interfaces, especially sequential and dynamic tasks.
This dataset extensively covers six scenarios and various tasks, addressing the previous research gap
in comprehensively evaluating models’ capabilities in graphic-based understanding. We conduct
extensive benchmarks on leading MLLMs and the first Video Agent ‘GUI-Vid’ finetuned on our
GUI-WORLD specifically for tasks requiring temporal information, achieving results comparable to
top-performing models, providing detailed insights into enhancing GUI-related capabilities.
7
Limitations
While our work presents significant advancements in the field of GUI agents, there are several
limitations that need to be addressed. Firstly, despite expanding the dataset to include various GUI
scenarios, our models still show limited generalization capabilities when applied to environments
10

## Page 11

not represented in the training data. This highlights the need for further research to improve the
adaptability and robustness of GUI agents in diverse and unseen environments. Additionally, the
accuracy of our models heavily relies on the selection of keyframes. Automatically extracted
keyframes often fail to capture the essential elements needed for accurate GUI understanding,
indicating the need for more sophisticated keyframe extraction techniques. Furthermore, although
VideoLLMs have shown improvements in handling dynamic content, their ability to understand and
predict sequential information in GUI tasks remains suboptimal. This suggests a necessity for future
work to focus on enhancing the temporal understanding capabilities of these models. Finally, the
training and fine-tuning processes for VideoLLMs require significant computational resources, which
may not be accessible to all researchers.
8
Potential Negative Societal Impacts
While our work aims to advance the capabilities of GUI agents for beneficial applications, it is
important to consider potential negative societal impacts. The use of GUI agents, especially those
capable of operating across multiple environments and platforms, raises significant privacy concerns.
Ensuring that these agents operate within strict ethical guidelines and that user data is handled
securely and responsibly is paramount. There is also the risk of misuse of advanced GUI agents for
malicious purposes, such as unauthorized access to sensitive information or automated exploitation of
software vulnerabilities. Establishing robust security measures and ethical usage policies is essential
to mitigate these risks.
References
[1] OpenAI.
Openai
models
-
gpt-4-vision.
https://openai.com/research/
gpt-4v-system-card, 2023.
[2] Haotian Liu, Chunyuan Li, Qingyang Wu, and Yong Jae Lee. Visual instruction tuning. In
NeurIPS, 2023.
[3] Shukang Yin, Chaoyou Fu, Sirui Zhao, Ke Li, Xing Sun, Tong Xu, and Enhong Chen. A survey
on multimodal large language models, 2024.
[4] Zhengyuan Yang, Linjie Li, Jianfeng Wang, Kevin Lin, Ehsan Azarnasab, Faisal Ahmed,
Zicheng Liu, Ce Liu, Michael Zeng, and Lijuan Wang. Mm-react: Prompting chatgpt for
multimodal reasoning and action, 2023.
[5] Chunyuan Li, Cliff Wong, Sheng Zhang, Naoto Usuyama, Haotian Liu, Jianwei Yang, Tristan
Naumann, Hoifung Poon, and Jianfeng Gao. Llava-med: Training a large language-and-vision
assistant for biomedicine in one day, 2023.
[6] Kai Zhang, Jun Yu, Eashan Adhikarla, Rong Zhou, Zhiling Yan, Yixin Liu, Zhengliang Liu,
Lifang He, Brian Davison, Xiang Li, Hui Ren, Sunyang Fu, James Zou, Wei Liu, Jing Huang,
Chen Chen, Yuyin Zhou, Tianming Liu, Xun Chen, Yong Chen, Quanzheng Li, Hongfang
Liu, and Lichao Sun. Biomedgpt: A unified and generalist biomedical generative pre-trained
transformer for vision, language, and multimodal tasks, 2024.
[7] Jiangyong Huang, Silong Yong, Xiaojian Ma, Xiongkun Linghu, Puhao Li, Yan Wang, Qing Li,
Song-Chun Zhu, Baoxiong Jia, and Siyuan Huang. An embodied generalist agent in 3d world,
2024.
[8] Wenyi Hong, Weihan Wang, Qingsong Lv, Jiazheng Xu, Wenmeng Yu, Junhui Ji, Yan Wang,
Zihan Wang, Yuxuan Zhang, Juanzi Li, Bin Xu, Yuxiao Dong, Ming Ding, and Jie Tang.
Cogagent: A visual language model for gui agents, 2023.
[9] Hanyu Lai, Xiao Liu, Iat Long Iong, Shuntian Yao, Yuxuan Chen, Pengbo Shen, Hao Yu,
Hanchen Zhang, Xiaohan Zhang, Yuxiao Dong, and Jie Tang. Autowebglm: Bootstrap and
reinforce a large language model-based web navigating agent, 2024.
[10] Chi Zhang, Zhao Yang, Jiaxuan Liu, Yucheng Han, Xin Chen, Zebiao Huang, Bin Fu, and Gang
Yu. Appagent: Multimodal agents as smartphone users, 2023.
11

## Page 12

[11] Runliang Niu, Jindong Li, Shiqi Wang, Yali Fu, Xiyu Hu, Xueyuan Leng, He Kong, Yi Chang,
and Qi Wang. Screenagent: A vision language model-driven computer control agent, 2024.
[12] Junyang Wang, Haiyang Xu, Jiabo Ye, Ming Yan, Weizhou Shen, Ji Zhang, Fei Huang, and
Jitao Sang. Mobile-agent: Autonomous multi-modal mobile device agent with visual perception,
2024.
[13] Biplab Deka, Zifeng Huang, Chad Franzen, Joshua Hibschman, Daniel Afergan, Yang Li,
Jeffrey Nichols, and Ranjitha Kumar. Rico: A mobile app dataset for building data-driven
design applications. In Proceedings of the 30th annual ACM symposium on user interface
software and technology, pages 845–854, 2017.
[14] Liangtai Sun, Xingyu Chen, Lu Chen, Tianle Dai, Zichen Zhu, and Kai Yu. Meta-gui: towards
multi-modal conversational agents on mobile gui. arXiv preprint arXiv:2205.11029, 2022.
[15] Sagar Gubbi Venkatesh, Partha Talukdar, and Srini Narayanan. Ugif: Ui grounded instruction
following. arXiv preprint arXiv:2211.07615, 2022.
[16] Christopher Rawles, Alice Li, Daniel Rodriguez, Oriana Riva, and Timothy Lillicrap. Android
in the wild: A large-scale dataset for android device control. arXiv preprint arXiv:2307.10088,
2023.
[17] Keen You, Haotian Zhang, Eldon Schoop, Floris Weers, Amanda Swearngin, Jeffrey Nichols,
Yinfei Yang, and Zhe Gan. Ferret-ui: Grounded mobile ui understanding with multimodal llms.
arXiv preprint arXiv:2404.05719, 2024.
[18] Evan Zheran Liu, Kelvin Guu, Panupong Pasupat, Tianlin Shi, and Percy Liang. Reinforcement
learning on web interfaces using workflow-guided exploration. In International Conference on
Learning Representations (ICLR), 2018. URL https://arxiv.org/abs/1802.08802.
[19] Shuyan Zhou, Frank F Xu, Hao Zhu, Xuhui Zhou, Robert Lo, Abishek Sridhar, Xianyi Cheng,
Yonatan Bisk, Daniel Fried, Uri Alon, et al. Webarena: A realistic web environment for building
autonomous agents. arXiv preprint arXiv:2307.13854, 2023.
[20] Xiang Deng, Yu Gu, Boyuan Zheng, Shijie Chen, Sam Stevens, Boshi Wang, Huan Sun, and
Yu Su. Mind2web: Towards a generalist agent for the web. Advances in Neural Information
Processing Systems, 36, 2024.
[21] Raghav Kapoor, Yash Parag Butala, Melisa Russak, Jing Yu Koh, Kiran Kamble, Waseem
Alshikh, and Ruslan Salakhutdinov. Omniact: A dataset and benchmark for enabling multimodal
generalist autonomous agents for desktop and web. arXiv preprint arXiv:2402.17553, 2024.
[22] Ziniu Zhang, Shulin Tian, Liangyu Chen, and Ziwei Liu. Mmina: Benchmarking multihop
multimodal internet agents. arXiv preprint arXiv:2404.09992, 2024.
[23] Longtao Zheng, Zhiyuan Huang, Zhenghai Xue, Xinrun Wang, Bo An, and Shuicheng Yan.
Agentstudio: A toolkit for building general virtual agents. arXiv preprint arXiv:2403.17918,
2024.
[24] Tianbao Xie, Danyang Zhang, Jixuan Chen, Xiaochuan Li, Siheng Zhao, Ruisheng Cao, Toh Jing
Hua, Zhoujun Cheng, Dongchan Shin, Fangyu Lei, et al. Osworld: Benchmarking multimodal
agents for open-ended tasks in real computer environments. arXiv preprint arXiv:2404.07972,
2024.
[25] Apple. Apple vision pro. https://www.apple.com/apple-vision-pro/, 2024.
[26] Wangjiang Zhu, Jie Hu, Gang Sun, Xudong Cao, and Yu Qiao. A key volume mining deep
framework for action recognition. In Proceedings of the IEEE conference on computer vision
and pattern recognition, pages 1991–1999, 2016.
[27] Xiang Yan, Syed Zulqarnain Gilani, Hanlin Qin, Mingtao Feng, Liang Zhang, and Ajmal Mian.
Deep keyframe detection in human action videos. arXiv preprint arXiv:1804.10021, 2018.
12

## Figures

![figure_1](figures/figure_1.png)
*Figure 1: GUI-WORLD: a comprehensive dataset for GUI understanding, holding significant potential for real-world applications. All screenshots appeared are selected in our dataset.*

![figure_2](figures/figure_2.png)
*Figure 2: Comparative performance of different MLLMs in six scenarios of GUI-WORLD. (a) Performance of four mainstream Image LLMs. (b) Performance of three Video LLMs and our GUI-Vid. (c) Performance among six methods. See subsection 4.2 for more details.*

![figure_3](figures/figure_3.png)
*Figure 3: An overview construction pipeline of GUI-WORLD.*

![figure_4](figures/figure_4.png)
*Figure 4: Left: Distribution of the number of keyframes and video lengths. Right: Length distribution for each type of question and its golden answer.*

![figure_5](figures/figure_5.png)
*Figure 5: An example in multi-window GUI scene as a case study.*

![figure_6](figures/figure_6.png)
*Figure 6: An overview of our fine-tuning architecture, focusing on GUI content alignment and instruction tuning.*

![figure_7](figures/figure_7.png)
*Figure 7: Fine-grained performance of GPT-4V in each software and website.*

![figure_8](figures/figure_8.png)
*Figure 8: Two stages of progressive training enhance GUI ability.*

## Tables

![table_1](tables/table_1.png)
*Table 1: Comparison of GUI datasets. ‘Sem.’: semantic instruction level, ‘VL’: Vision-Language, ‘Seq.’: Tasks for sequential images, ‘Cro.’: Cross-app or multi-window tasks, ‘Dyn.’: Tasks for dynamic GUI content.*

![table_2](tables/table_2.png)
*Table 2: The statistics of GUI-WORLD. For Android, we select videos from Rico [13] and randomly sample 10 frames. Avg. Frame refers to the average number of frames in each keyframe, and Avg. Anno. refers to the average number of manually annotated user actions in each keyframe.*

![table_3](tables/table_3.png)
*Table 3: Examples of diverse question types in GUI-WORLD.*

![table_4](tables/table_4.png)
*Table 4: The overall performance in six GUI scenarios for MACQ and Free-form queries. ‘D.C.’ means detailed caption, and ‘C.C.’ means concise caption. ‘R.’, ‘E.’, and ‘H.’ denote random-selected, programmatic-selected, and human-selected keyframes, respectively. ‘MC’ means Multiple-Choice QA and ‘Free’ represents the average score of all free-form and conversational queries.*

![table_5](tables/table_5.png)
*Table 5: Detailed scores for each tasks in Software scenarios. ‘Dyn.’ refers to queries on dynamic GUI content, and ‘Pred.’ indicates prediction tasks.*

![table_6](tables/table_6.png)
*Table 6: The overall results for ablation study on GUI-Vid finetuning. F.K. and E.K. mean keyframes during the finetuning and evaluation process respectively. I. means Image, and V. means Video.*

![table_7](tables/table_7.png)
*Table 7: GPT-4o average performance in six GUI scenarios under low and high resolution.*
