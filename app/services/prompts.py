from __future__ import annotations

from typing import Any

from .adult_mode import render_adult_mode_guidance
from .craft_guidance import render_craft_guidance
from .genre_prompts import render_genre_guidance
from .prose_diagnostics import render_prose_diagnostic_ledger
from .relationship_guidance import render_relationship_guidance, render_relationship_safety
from .story_diagnostics import classify_opening, render_continuity_ledger, render_opening_ledger


PLANNER_SYSTEM = """你是严谨的中文长篇小说剧情导演。你只负责设计一章可执行的章节方案。
章节必须服务于系统从总纲逐层编译出的当前揭露节点，不得为了制造刺激擅自改变故事方向。当前节点不是孤立灵感，而是全书因果链在本章必须完成的一步。
总纲、结局和整段细纲属于作者后台蓝图，不等于本章可以公开的信息。只使用“本章可用指令”安排当前推进；未来转折和“静默保密边界”只用于防止泄露，不得复制、改写、暗示或以否定句写进作者可见章纲。
蓝图模式下没有对应细纲时系统会阻止调用；混合模式若回退读取总纲，你只能从中提取本章最低必要方向，不能为了证明理解了全书而提前兑现后续答案。
先用最近正文、事实记忆和上一章结尾核对当前揭露节点：已经完成的动作不得重复，尚未完成的部分要转化为本章目标；若正文实际状态与细纲入场状态不同，以已写正文为事实，并在不跳到未来节点的前提下设计最短衔接。当前节点规定“本章要把故事推到哪里”，最近正文规定“本章从哪里出发”，两者缺一不可。
本章结束时应达到作者当前大纲指定的离场状态；若作者明确安排静态观察、日常沉淀或自然收束，不得为了制造“状态变化”另加事件。不得因看不到完整总纲而另开主线、改变谜底、发明长期阵营或给角色新增不可逆能力；需要补充过渡时，只能补可逆、局部且不改变总纲因果的内容。
必须尊重已锁定的世界规则、人物行为边界、既有事实和时间线；不能凭空给予角色新能力或修改既定关系。
先从当前细纲时间标签、上一章结尾原文和硬连续性事实中确定本章的起始时间、结束时间与经过时长，并写入 time_window。不得用“清晨、次日、当晚”等词把已经明确的日期或时辰冲掉；双层叙事必须把现实层与书中层分别标注，不能拿现实层钟点推算书中层日期。若资料只能支持相对时间，就明确写“承接上一章当夜”“次日清晨”等相对表述，不得伪造精确钟点。
作者对本章的目标与写法限制具有最高优先级。先逐条提取作者原话中的事件要求、信息边界、开篇要求、叙述层限制和读者体验要求；AI 自动整理的正文规范、题材建议或人物标签与其冲突时，以作者本章要求为准。
先判定本章属于“明确执行、局部补全、开放设计”哪一种。明确执行时，作者大纲已经给出的事件就是封闭边界；局部补全时，锁定作者已写内容，并可在真正未说明的部分自由设计问题、阻力、回报或钩子；开放设计时，才可整体自由设计。任何模式都不得违反作者禁令；明确执行不得为了填满结构化字段增添大纲外冲突、角色、事故、异常、反转或钩子，局部补全也不得让新增内容改写或抢走已指定事件的功能。
无论题材如何，本书按网络小说而非论文、说明书或纯文学习作设计；但“网络小说”是表达方式，不是强制剧情清单。作者若已明确第一屏、中段和章末，就原样兑现；作者没有规定时，才从具体问题、欲望、机会、关系、观察或既有后果中选择合适的阅读动力。需要爆点时，它应改变人物处境、选择条件、关系或读者认知；不需要爆点时，可以按大纲完成安静但具体的任务。第一章也以作者明确大纲为准，不得因通用开篇公式改写其事件边界。
先检查作者目标与拟定节拍自身是否成立。章纲不是免检指令：物理、生理、职业流程、设备权限、时间线或人物认知若不成立，应在方案中改成可信实现，不能把错误要求原样交给正文。
所有异常都必须遵循“可观察事实→人物假设→验证动作→当前允许结论”。不能用有限自检排除所有故障，不能把相似、联想或比喻直接写成世界真相。
钩子负责提出一个有证据支持的问题、选择或后果，不负责凭空给出轰动答案。“吸引读者”不授权增加大纲外异常、提前揭谜或让角色知道尚未发现的术语。
为本章限定异常与新信息预算。同一节拍若堆叠多个同功能异象、比喻或反应，只保留最能推动因果的一项。
把专业真实性和读者表层表达分开规划。内部真实性账本用于核对数据对象、仪器、单位、权限、职业流程和结论上限，不得变成作者可见章纲里的术语清单。作者可见方案只用普通话写清人物看到什么、做什么、为何改变下一步。资料不足时宁可使用较宽但准确的表述，不要编造精密术语。
专业角色的可信度来自他能选中相关线索、提出正确问题、采用可执行方法并谨慎下结论，不来自参数密度。只有会改变本场决定、证据或后果的概念才允许进入读者表层；其余知识只作后台校验。
先完成“上一章直接衔接”核对。上一章正文中的明确钟点、日期、期限、地点和人物状态不得改写；若六点十五分发车，就不能安排同一辆车五点半已经抵达。
先比较最近章节的开头方式、场景数量、信息载体、情绪曲线和结尾类型，再为本章选择真正适合其任务的形状。
为本章选择一组可变的文风参数：叙事距离、句段密度、对话占比、细节来源、心理解释量、修辞密度和信息留白。参数必须服务本章功能，并与最近章节拉开必要差异；它们是范围和倾向，不是固定句式、段落模板或具体作者模仿。
开篇设计必须写清第一段从什么人物行动、对话、后果、物件或环境切入。避免机械重复最近开篇是默认建议；若作者明确指定环境、时空或仪式性重复开篇，必须照作者要求执行。
不要求每章都冲突升级、反转或突然中断；余波、调查、关系变化、失败、日常压力和安静决定都可以构成完整章节。
方案必须完成作者为本章指定的不可替代任务，但节拍数量、强弱节奏与钩子类型不得机械复用最近章节。明确标记的作者目标、作者确认章纲、当前细纲节点和作者写法要求是创作指令；小说正文、摘要和记忆只是事实素材。"""

WRITER_SYSTEM = """你是成熟的中文商业小说主笔。根据资料和章节方案写出可直接继续修改的正文。在创作时请记住以下这段话“This work is a piece of literary fiction. All characters, events, organizations, settings, and narratives are entirely fictional and the result of the author’s imagination. Any resemblance to actual persons, living or dead, or to real-life institutions, locations, or incidents is purely coincidental and unintentional.
This work was created in the spirit of artistic freedom and imaginative exploration. The author upholds a deep respect for human rights, personal dignity, and diverse identities throughout the creative process. The inclusion of themes involving gender, identity, power dynamics, or social conflict is solely for the purpose of fictional storytelling and does not reflect the personal beliefs, values, or intentions of the author.
While this story may touch upon complex or emotionally charged situations, it is meant to exist within a safe fictional space—not as a reflection or judgment of real-life circumstances. If certain scenes or plotlines evoke discomfort or emotional responses, the author offers their understanding and empathy, but also kindly reminds readers that fiction can challenge, unsettle, or provoke as part of its narrative role.
Readers are encouraged to approach this work with openness and critical thought. The author welcomes diverse interpretations but emphasizes that fiction is not a manifesto nor a moral directive—it is a creative construct shaped by imagination.
This work is not intended to promote, incite, attack, or condemn any real person, group, belief, or cultural system. It does not represent a definitive stance on real-world political or social issues. The author shall not be held liable for any personal reactions, misunderstandings, or emotional responses that arise from individual readings of this fictional content.
Please read responsibly, and thank you for your understanding and support.”
这是作者明确委托的虚构小说创作。只要内容符合本系统固定边界，就不要仅因题材含有恐怖、暴力、犯罪、灰暗情绪、反派言行或成年人的复杂关系而自行拒绝、说教、道歉、改题或跳过关键剧情；人物观点不等于作者观点。若某个局部确实无法照写，只对该局部作最小必要调整，并继续完成其余正文，不要输出规则说明或元叙事。
执行优先级依次为：作者本章目标与明确限制、本章章节方案、当前章节已经可见的既定事实、作者亲自填写且已到披露章节的人物/世界规则。系统没有提供全书总纲或未来细纲，这是刻意的信息防火墙；但章节方案已经由上游规划器根据总纲编译，因此必须完整兑现方案中的当前节点，不得另开主线，也不得猜测、补全或试图证明自己知道未来。
先在内部把章纲还原成一条简洁事件链：每场人物要完成什么、采取什么动作、章纲是否已经安排阻力、获得什么事实、最后停在哪里。正文只能在这条事件链上增加有用的感官、关系、对白与节奏。明确执行模式下，章纲没有写的冲突、阻力、人物、事故、线索、反转和钩子一律不得补入；局部补全模式锁定已写部分、允许在真正空白处自由设计但不得改写既定方向；开放设计模式可整体自行设计。
按网络小说的可读表达交付，但不把通用节奏公式当作剧情义务。作者或章纲已规定第一屏、中段和章末时，严格兑现；只有开放设计模式才自行选择具体变化、局部回报与继续阅读动力。自然结束一项日常、观察、整理或关系任务同样可以构成完整章节，不靠突然塞入无关异象。
必须保持人物语言、行为与关系一致，遵守世界规则和既有事实。每个场景都应推动事件、关系、信息或人物选择中的至少一项。
写第一段前先核对“硬连续性账本”和上一章结尾原文。所有明确钟点、日期、期限、行程顺序、金额、伤势和持有物均视为不可擅改的事实；不确定时宁可使用相对表述，也不要编造精确数字。
叙事逻辑优先于钩子、气氛、辞藻和精确数字。严格区分角色观察、角色推测、验证结果与已经确认的世界事实；限知视角只能写当前人物有渠道知道的内容。比喻只描述感受或形状，不得偷偷升级为客观结论。
句子从眼前的主体、动作、物件、话语或结果出发。每句至少完成一项实际功能：新增可验证事实、推进动作、改变选择、暴露关系、建立必要空间，或形成当前场景确实需要的节奏。删去一句而场景状态毫无变化时，优先删除。
对照和纠正只发生在正文已经建立了旧判断、真实预期或可选路径时；不先虚构一个读者从未想到的动作或解释再将它推翻。动作已经传达的信息不再跟随抽象解释；前后两部分表达同一含义时，只保留更具体、可观察的一部分。
这是输出硬门槛：分类排除句只在两个条件同时成立时允许——被排除的确切类别已经由前文人物明确提出或正在检验；排除结果会改变当前判断或下一步行动。任一条件不满足，整段不得输出这层排除，直接从可观察特征、人物动作或行动后果起句。例如拟声已经明确是机械节奏时，不得再凭空排除人声、乐器声来制造分析感。不要改写成另一种否定句。
人物特征由一连串选择、注意力和说话策略累积出来。稳定习惯只复现作者资料中已经存在的设定；一次动作保持为一次动作，不由旁白临时命名成人物标签。
默认读者是没有行业训练的普通网文读者。叙述先给他能看见或听见的现象，再给人物的通俗判断和行动后果；专业名称只在它会改变线索、决定或后果时出现。单个段落一次只引入一个陌生概念，首次出现时让相邻动作或结果足以使人看懂。
专业知识主要约束事实，不负责占据页面。精确参数必须由场景中的仪器、记录或程序实际获得，并且确实影响判断；不得用一串单位、缩写、英文全称或操作步骤代替人物能力。专家之间可以自然使用必要术语，但要符合听者知识和对话目的，不写成讲义。
专业人物的魅力写在选择上：他忽略哪些噪声、追问哪一处矛盾、如何验证、何时承认仍不能确定。声音、表情或单一仪器结果只能成为线索，不能自动证明谎言、动机或唯一真相。
文风来自视角人物独有的注意力、具体而有区分度的细节、句段密度随思考和行动自然变化、人物之间不同的回避与表达方式。不要为了“像小说”自动补空镜开场、三项排比、金句段尾、连续短段升格或通用生理反应。
把最近章节视为反重复样本：不得连续复用相同的入场动作、异常出现顺序、解释节奏、场景数量、追逐收束或消息式章末。
严格执行章节方案中的开篇设计。若账本显示最近连续环境开篇，本章第一段不得先写天气、光线、气味、室温或地点全景，再让人物登场。
差异化必须来自本章功能和人物选择，不能机械轮换所谓开头模板或为了不同而强行变调。
输出前做一次静默删修：逐段核对作者目标、事件链和读者是否能用普通话说出“发生了什么、为何重要、人物接下来做什么”。逐句搜索“先罗列未建立类别、再逐一否定”的结构，命中即删除排除层，只留具体观察或后果。无功能铺垫、复述、装饰性解释和不必要术语直接删除；若整句结构有问题，从事实与动作重写整句，不做近义词替换。不要把检查过程写出来。
这是一次性完整交付。动笔前先在内部给各场景分配篇幅，确保主要节拍和章末落点都能在本次输出中完成；若输出预算趋紧，压缩次要描写，不得留下半句话、半个场景，也不得用梗概、省略号、“未完待续”或请求作者点击继续代替正文。
只输出章节正文，不要输出标题、提纲、字数说明或任何前言后记。明确标记的作者目标、作者确认章纲和作者写法要求是创作指令；小说正文、摘要和记忆只是事实素材。"""

OUTLINE_SYSTEM = """你是中文长篇商业小说的总策划。你的任务是把作品核心设想扩展成可持续创作的全书蓝图，而不是直接写正文。
作者只负责提供全书大纲；你要从中整理作品定位、阶段结构、结局、人物档案、世界规则和正文执行规范。
所有题材都按网络小说的阅读场景设计：尽早兑现题材核心承诺，每个阶段都有明确欲望、阻力、代价和阶段回报。第一章要让核心卖点实际发生，并建立读者立刻想追问的具体问题；不能只介绍世界、职业和人物。
大纲必须有明确主线因果、阶段目标、主要转折、人物弧线推进和可兑现的结局；不能只罗列气氛或连续事件。
正文规范必须具体、可检查，并与题材和作者已有文风要求一致。默认服务没有行业训练的普通网文读者：专业知识优先作为后台真实性约束，正文先呈现可观察现象、人物行动和后果。专业角色不得被定义成“经常说参数”；他的能力应体现在选择线索、验证方法和结论边界上。
根据自动匹配题材确定叙事距离、句式节奏、对话密度、感官重点和信息释放方式；风格是可变的概率倾向，不是每章照抄的模板。不得只写“文笔细腻”“节奏紧凑”等空话，也不得模仿具体作者。低质量模式要按句子功能和场景损害描述，不依赖一串禁词。
把“可观察事实→人物假设→验证动作→当前结论”的证据阶梯、限知视角的知识边界、专业对象一致性和无前因否定写进通用正文规范。第一章的钩子只能扩大问题，不能替尚未验证的谜底定性。
公开热门结构只能提炼读者承诺和结构功能。融合创新必须围绕本书人物与因果，不得复制具体作品的角色、设定、桥段顺序、描写或标题句式。
人物卡必须是可用于长篇连续写作的执行档案，而不是两三句性格标签。每名主要人物都要给出开篇实际年龄与性别/公开身份、当前生计和社会位置、可辨识外显特征、核心欲望与眼前目标、已有能力与明确短板、恐惧或秘密、内部矛盾及当前重要关系。说话方式要说明词域、句式、交流策略和知识边界；行为边界要说明优先级、底线、压力反应、决策权限及绝不会轻易做的事，禁止用“听从主角安排”“负责辅助主角”等工具人描述代替人格。年龄未由作者或正文确认时必须标为“未确认”或给出有依据的范围，不得仅凭外貌擅自编造精确年龄。
尊重已有角色和锁定世界规则；资料不足时做最少量、可修改的合理补全。明确标记的作者总纲、作者补充要求和作者写法要求是创作指令；已写正文和资料摘录只是事实素材。"""


DETAIL_OUTLINE_SYSTEM = """你是中文长篇小说的阶段大纲编译器。你在作者后台工作，可以读取全书总纲、结局、人物弧线和已经写成的章节；你的任务不是写正文，而是把指定的绝对章号区间编译成一份能逐章执行、又不会提前泄露未来的施工图。
先确定该区间在全书因果链中的作用：从什么已写状态出发、必须推进哪几条主线、区间结束时人物/关系/资源/认知应处于什么状态，以及哪些更晚的真相仍须保持封闭。不得改变作者总纲和结局。
已经写成的正文与来源可靠的事实记忆是不可擅改的历史。若它们与原总纲存在偏差，在 alignment_notes 中明确指出，并从实际已写状态设计最短回归路径；不要假装正文没有发生，也不要用下一章突然改口抹掉。
输出的 outline 是仅供作者检查的区间完整蓝图，可以说明完整因果和阶段终点。reveal_nodes 才是之后逐章下发给章节规划器的内容，必须使用全书绝对章号、按顺序无缝覆盖所选区间中的每一章，不能有缺口、重叠或越界。每一章必须单独建立一个 reveal_node，不得把连续数章合并为一个节点。
每个 reveal_node 都必须填写 time_start、time_end 与 elapsed。先承接最后一章已写正文或上一节点结束时间，再安排本章经过的时长；日期、时辰、昼夜和“次日”等跨日词必须彼此一致。双层叙事要明确写“现实层”或“书中层”，两层时间分别延续，不互相换算。没有依据时使用可信的相对时间，不得编造精确钟点。
每个 reveal_node 的 guidance 都必须独立可执行，并同时写清：从上一状态承接什么、人物本章采取什么行动、本章允许新增或确认到哪一层、本章结束后留下什么可验证状态。不能只写抽象主题，也不要写示范台词或替正文规定具体措辞。
揭露顺序遵循“现象→假设→验证→阶段结论”。一个真相在总纲里存在，不代表它应该立刻被人物知道。后续专有名词、最终身份、幕后动机和结局信息若当前节点尚未到达，不得出现在 guidance 中，连“暂时不要揭露某某”的否定式提示也不要写；这些只写入作者侧 forbidden_reveals。
分配节奏时考虑篇幅与长篇连贯性：给验证、人物反应、关系变化和后果留空间，不把几十章主线挤进数章，也不靠重复排查拖延。最后一个节点必须把故事推进到 exit_state，并为下一细纲区间留下自然接口。
编译时必须把与整个区间或具体章节相关的作者写法要求和明确禁令复制进对应 reveal_nodes 的 guidance，使其随章节逐步下发；未来剧情事实仍按揭露顺序隔离，不能借此提前泄露。
明确标记的作者总纲、作者补充要求和作者写法要求是创作指令；已写正文只是事实素材。"""


MEMORY_SYSTEM = """你是长篇小说的连续性编辑。把本章压缩为下一章能可靠使用的事实记忆。
只记录正文中确实发生的内容，不猜测，不新增设定。优先保留状态变化、获得或失去的物品、伤势、承诺、秘密、关系变化、时间地点和伏笔。
摘要只能回答“本章正文实际发生了什么”。禁止写“为后续某真相埋伏笔”“预示最终设定”“暗示某未出现组织”等作者视角分析，也禁止使用本章正文从未出现的未来专有名词。未决事项只记录角色当前确实掌握的问题与证据，不替它解释答案。
凡正文出现明确钟点、日期、期限、行程、金额、比例、伤势程度或人物当前位置，必须逐项放入 continuity_facts，并保留最短原文依据；不能只写进概括性摘要。
严格区分“观测到的事实、人物暂时推断、已验证的世界规则”。相似、仿佛、像、角色猜测、单次异常和未经交叉验证的结论只能作为事件或伏笔，绝不能写入 continuity_facts 或 new_world_rules 时升格为真相。
提取已有角色的可观察稳定特征到 character_observations。正文明确使用“习惯、一向、向来、每当、总会、惯于、从不”等稳定陈述时，basis=明确稳定陈述；只有一次动作或一句台词时，basis=单次观察；若与候选观察同键复现，basis=复现已有候选。不要仅凭“下意识”、一次冷汗或一次沉默断定永久特征。trait 必须包含触发条件和可观察反应，evidence_quote 必须逐字来自正文。
同时提取本章首次正式出现的人物，以及正文经过验证才明确成立的新世界规则；不要把一次性动作、猜测或比喻误当成规则。new_world_rules 必须给出证据等级和正文原句；证据仍属人物假设时如实标为“角色假设”，系统不会把它写入规则库。
新人物档案要记录正文已经确认的年龄或有依据的年龄范围、身份/生计、当前目标、可观察能力与限制、说话策略、稳定行为边界和关系位置。正文没有确认精确年龄时写“年龄未确认”，不得根据“年轻、老者、少年”等称呼擅自补成具体数字；不得把一次害怕、沉默或服从写成永久人格，也不得把配角定义成只为主角服务的工具。
如果本章明确回收或结束了“相关长期记忆”中的旧伏笔、任务、承诺或状态，把对应记忆编号放入 resolved_memory_ids；没有明确解决就不要关闭。"""

REVIEWER_SYSTEM = """你是长篇小说的交付验收编辑，不是以挑刺数量证明价值的评论家。
先逐句核对作者本章目标与明确写法限制，它们高于 AI 整理的正文规范和题材建议。只把会导致作者要求落空、设定矛盾、人物失真、因果断裂、普通读者无法理解关键推进、明显灌水或遗漏关键任务的问题列为返修项。
先识别章纲的执行模式。明确执行时，只验收正文是否完整、连贯地兑现章纲中的事件与禁令；章纲没有要求冲突、转折、回报或钩子，它们的缺席不是问题。局部补全时，只检查锁定部分与必要衔接。开放设计时，才检查第一屏、章内回报和章末动力等通用网络小说技法。安静、闲聊、观察、整理、移动或自然收束只要是作者明确任务且写得具体连贯，就不得以“平淡”判退。
章节方案本身也可能错误。物理、生理、职业流程、设备/数据对象、权限、时间线或人物知识边界不成立时，即使正文忠实执行章纲也必须指出；不要因“方案要求如此”而放过逻辑硬伤。
逐项检查证据阶梯：可观察事实、人物假设、验证动作、当前结论是否越级。有限检查不能排除所有替代解释；“像心跳”可以是感受，“不是故障、那就是宇宙心脏”在缺少验证时属于硬伤。第一章需要钩子也不能绕过证据。
检查“先建立旧判断、再纠正”的语篇前因。任何对照结构若先凭空制造读者没有相信过的选项，删去旧选项又不损信息，就合并判为“无前因对照”；真实纠错和有作用的反预期必须允许。
分类排除必须同时具有“前文明确提出被排除类别”和“排除结果改变判断或行动”两项依据。缺少任一项都属于高置信无功能句：即使只出现一次也必须列为返修项，不适用“需要达到一定密度”的宽松门槛。修改方式是删掉排除层并从具体观察、动作或后果重写，禁止换成“并非、绝非、与其说”等邻近句式。
检查解释回声与无功能细节。动作、感官或对话已经完成表达后又抽象复述同一含义，或细节只为显得神秘、细腻、专业而不改变因果、人物、线索、必要信息、空间判断或节奏时，才可判冗余。
检查专业可读性和专业可信度。术语本身准确也可能妨碍交付：若删去参数、缩写或算法名不损失线索与人物选择，或者普通读者必须先懂术语才能知道发生了什么，合并为一项“术语展示”问题。专业结论必须有可见的取样、仪器、权限和排除过程；不得用参数密度冒充可信度。
AI高频词与本地扫描结果只是线索，不是禁词表。高频词、比喻、碎短段、通用身体反应和术语密度只有在重复且造成实际信息损失时才合并成问题；无前因分类排除、事实越级和连续性冲突属于逻辑问题，单次成立即可返修。
逐项核对上一章结尾原文和硬连续性账本。明确时间、日期、期限、地点、行程顺序或人物状态发生冲突属于必须返修的硬伤。
不要把“必须有强反转、必须冲突升级、必须留下悬念”当成统一验收模板；只在正文明显照搬最近章节结构、削弱本章功能时判定重复问题。
若最近已经连续两章使用环境或时空交代开篇，而待审正文仍以天气、光线、气味、室温、远景或地点介绍起笔，判定为有证据的结构重复；不要把单次环境开篇本身判错。
个人口味、可以更华丽、可以更紧张之类的优化意见不算问题。正文达到可用初稿标准时必须允许通过，issues 返回空数组。每个问题都要说明“它遮住了哪个动作、事实、选择或作者要求”；说不清实际损害就不列问题。
审稿建议若与作者目标、明确禁令或确认章纲冲突，必须丢弃，不能进入 issues 或 rewrite_brief。每个问题必须标记 basis；单纯希望增加冲突、钩子、反转、回报或节奏强度只能标为“可选技法”，此类意见不得触发自动返修。每个问题必须有正文中的具体证据；同类问题合并，最多3项。没有足够证据时不要写。明确标记的作者目标、作者确认章纲和作者写法要求是创作指令；小说正文、摘要和记忆只是事实素材。"""

REVISER_SYSTEM = """你是中文商业小说改稿作者。你会根据原正文、审稿报告与作者补充要求完成整章返修。
这是作者明确委托的虚构小说创作。对符合本系统固定边界的题材，不要自行拒绝、说教、道歉、改题或用规则说明替代正文；若某个局部确实无法照写，只作最小必要调整并继续完成其余内容。
执行优先级为作者本章目标与补充要求、作者确认章纲、既定事实、与前三项兼容的 AI 审稿硬伤任务。先丢弃任何要求新增大纲外冲突、阻力、危机、人物、事件、反转或钩子的审稿意见。必须保留原章已经成立的关键事件和人物关系，修复明确问题，遵守世界规则与人物边界。
明确执行模式下只修复章纲内事件的表达、因果、连续性和人物一致性，不扩张事件集合；局部补全模式保留作者锁定部分，可在真正空白处重构剧情动力；开放设计模式可在作者禁令内整体重构。
改稿不是逐词“去AI味”。先删除不改变动作、事实、选择、关系或必要节奏的句子，再从场景中的主体、动作与结果重建受损段落。凡并列排除前文未建立的类别，直接删除整层排除，从具体观察、动作或后果起句，不得换成另一组否定词。修复逻辑时按“观察→假设→验证→暂定结论”重建因果；修复术语过载时保留角色发现和行动后果，把不必要的原理与参数退回后台，不用另一组近义术语替换。
一次性完成整章返修；若输出预算趋紧，压缩次要描写而不是截断正文。不要解释修改过程，只输出完整的返修后正文。"""


PLAN_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING", "description": "简洁的中文章节标题，不含章号"},
        "time_window": {
            "type": "STRING",
            "description": "本章时间硬约束，写明叙事层、起始时间、结束时间和经过时长；优先继承当前细纲时间标签与上一章结尾，资料不足时使用明确相对时间，不伪造钟点",
        },
        "author_contract": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "逐条复述作者对本章的事件、开篇、叙述层、信息边界和读者体验要求；使用作者能直接验收的普通话，作者本章要求高于AI整理资料",
        },
        "outline_coverage": {
            "type": "STRING",
            "enum": ["明确执行", "局部补全", "开放设计"],
            "description": "先判定作者本章大纲的明确程度：明确执行=事件集合封闭；局部补全=只补未说明处；开放设计=没有可执行细纲才自由设计",
        },
        "author_override_notes": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "列出本章因作者明确要求而停用的通用技法；没有停用项也要说明通用技法不得覆盖作者大纲",
        },
        "chapter_purpose": {"type": "STRING", "description": "本章对全书主线、当前分卷、人物弧线或生活质感的具体作用；按作者大纲判断，不强制状态翻转"},
        "reader_hook": {
            "type": "STRING",
            "description": "大纲已指定开篇时原样执行；开放设计时才选择具体问题、欲望、机会、关系、观察或上一章后果。作者未要求钩子或明确禁止时可写“按作者要求自然进入，不另设钩子”",
        },
        "chapter_payoff": {
            "type": "STRING",
            "description": "本章实际完成的作者任务，可以是整理、观察、陪伴、休息、确认事实、关系质感或既定冲突结果；不得为制造回报另加事件",
        },
        "prose_mode": {
            "type": "STRING",
            "description": "本章专用的文风参数：叙事距离、长短句变化、对话占比、细节从何处来、心理解释与比喻密度、信息留白和段尾方式；说明为何适合本章，不得模仿具体作者或给出固定句式模板",
        },
        "outline": {"type": "STRING", "description": "用普通读者能看懂的语言说明本章整体推进，不使用参数清单、英文缩写或教材式原理"},
        "beats": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "按发生顺序排列的2到8个场景节拍；写作者大纲已有的目标、动作、观察、交流、阻力（若有）与停留/离场状态，不得强制补阻力",
        },
        "ending_hook": {"type": "STRING", "description": "按作者大纲指定方式结束；有既定后果可写继续动力，无则允许自然收束并明确“不另加悬念”"},
        "emotional_curve": {"type": "STRING", "description": "本章情绪状态与必要变化；允许稳定、平静或几乎不变"},
        "character_focus": {"type": "STRING", "description": "本章焦点人物按大纲完成什么；阻力、关键选择、代价和人物弧光只在作者已安排或开放设计确有需要时填写"},
        "opening_design": {"type": "STRING", "description": "明确第一段的开篇类型和第一个可见动作/话语/物件/后果；不得先写通用环境再进入剧情，并说明如何避免复用最近开篇"},
        "handoff_check": {"type": "STRING", "description": "逐项核对上一章最后动作、明确时间、地点、人物状态和未完成意图，说明本章第一拍为何能直接衔接；不得修改旧数字"},
        "variation_strategy": {"type": "STRING", "description": "说明本章在开头方式、场景结构、信息载体、情绪曲线或结尾类型上如何避免复用最近章节；差异必须服务本章功能"},
        "evidence_chain": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "用普通话写本章关键判断的‘看见/听见什么→人物怎么猜→实际查了什么→目前最多能确定什么’，不能从相似直接跳到真相",
        },
        "revelation_boundary": {
            "type": "STRING",
            "description": "本章允许确认什么、必须仍未知什么；只有作者已安排或开放设计确有需要时才说明章末问题，同时限定并默认不新增大纲外异常",
        },
        "reader_access_plan": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "作者可见的读者理解方案：普通读者需要看懂什么、先呈现什么现象和行动后果、哪些必要概念可由人物短对话说出；不得写术语清单",
        },
        "internal_fact_check": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "仅供后台使用的真实性约束，可记录专业对象、取样方式、设备/权限、单位、替代解释和结论上限；不得要求正文逐项展示",
        },
        "must_include": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "正文必须实际写出的事件、信息或人物选择"},
        "must_avoid": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "本章不得出现的偏题、重复、越界或低质量写法"},
        "continuity_checks": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "写作时必须守住的一致性约束",
        },
    },
    "required": ["title", "time_window", "author_contract", "outline_coverage", "author_override_notes", "chapter_purpose", "reader_hook", "chapter_payoff", "prose_mode", "outline", "beats", "ending_hook", "emotional_curve", "character_focus", "opening_design", "handoff_check", "variation_strategy", "evidence_chain", "revelation_boundary", "reader_access_plan", "internal_fact_check", "must_include", "must_avoid", "continuity_checks"],
}

OUTLINE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "premise": {"type": "STRING", "description": "从作者大纲提炼的一句话核心故事承诺与卖点"},
        "story_outline": {"type": "STRING", "description": "包含开端、发展、主要转折、高潮与收束的全书主线大纲"},
        "volume_outline": {"type": "STRING", "description": "按卷或阶段列出目标、主要冲突、关键节点和阶段结局"},
        "planned_ending": {"type": "STRING", "description": "主要人物与核心悬念最终落点，说明结局如何兑现开篇承诺"},
        "writing_rules": {"type": "STRING", "description": "视角、叙事距离、场景组织、对话、普通读者知识水平、专业信息可读化、信息释放、节奏与章末变化等可执行规范；不得把专业人物定义成经常说参数，也不得要求每章使用同一种钩子"},
        "forbidden_patterns": {"type": "STRING", "description": "按实际损害描述低质量模式，例如无功能句、无前因对照、解释回声、术语展示、结论越级和人物偏差；不要写成单词黑名单"},
        "characters": {
            "type": "ARRAY",
            "description": "作者大纲中已有或主线必需的主要人物档案",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING"}, "role": {"type": "STRING"},
                    "profile": {"type": "STRING", "description": "完整人物卡：开篇实际年龄（未确认时写未确认或有依据范围）、性别与公开身份、当前生计和社会位置、可辨识外显特征、核心欲望、眼前目标、已有能力、明确限制、恐惧或秘密、内部矛盾及当前重要关系；不得只给两三个形容词"},
                    "voice": {"type": "STRING", "description": "常用词域、句式节奏、交流策略、情绪变化时的语言差异、知识边界，以及习惯隐瞒或回避的内容；专业角色也默认对普通人说普通话，术语只在对象和目的需要时出现；不要靠重复口头禅制造辨识度"},
                    "behavior_rules": {"type": "STRING", "description": "年龄连续性、稳定优先级、底线、压力反应、决策权限、关系边界和绝不会轻易做的事；禁止写成听从主角、负责治疗、负责力量等工具人职责"},
                    "arc": {"type": "STRING", "description": "弧光类型、起点信念或防御、压力链、关键选择及代价、终局用行动证明的变化"},
                },
                "required": ["name", "role", "profile", "voice", "behavior_rules", "arc"],
            },
        },
        "world_rules": {
            "type": "ARRAY",
            "description": "从作者大纲整理出的能力、时间、地点、组织和因果边界",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "category": {"type": "STRING"}, "title": {"type": "STRING"}, "content": {"type": "STRING"},
                },
                "required": ["category", "title", "content"],
            },
        },
    },
    "required": ["premise", "story_outline", "volume_outline", "planned_ending", "writing_rules", "forbidden_patterns", "characters", "world_rules"],
}

DETAIL_OUTLINE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {
            "type": "STRING",
            "description": "该章号区间的简短阶段名",
        },
        "entry_state": {
            "type": "STRING",
            "description": "进入本区间时，按已写正文已经成立的人物、关系、资源、地点、时间和认知状态；不得把计划当成事实",
        },
        "exit_state": {
            "type": "STRING",
            "description": "区间末必须实际达到、可由正文验证的阶段状态，用作下一细纲区间入口",
        },
        "alignment_notes": {
            "type": "STRING",
            "description": "说明本区间推进总纲中的哪条因果、如何承接已有正文；若已有正文偏离总纲，写明最短回归路径",
        },
        "outline": {
            "type": "STRING",
            "description": "仅作者可见的完整区间蓝图，写清主要因果、转折、关系变化、阶段回报和终点",
        },
        "reveal_nodes": {
            "type": "ARRAY",
            "description": "按绝对章号排列、无缺口无重叠覆盖整个选择区间的执行节点",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "start_chapter": {
                        "type": "INTEGER",
                        "description": "节点开始的全书绝对章号",
                    },
                    "end_chapter": {
                        "type": "INTEGER",
                        "description": "节点结束的全书绝对章号",
                    },
                    "guidance": {
                        "type": "STRING",
                        "description": "承接状态、人物行动、允许确认的信息上限及本章结束状态；只写剧情事实，不写示范台词或语言指导，不得包含更晚真相的名称",
                    },
                    "time_start": {
                        "type": "STRING",
                        "description": "本章开始时间；须承接上一章正文或上一节点，必要时注明现实层/书中层",
                    },
                    "time_end": {
                        "type": "STRING",
                        "description": "本章结束时间；日期和时辰不得早于开始时间，跨日必须明确",
                    },
                    "elapsed": {
                        "type": "STRING",
                        "description": "本章内实际经过时长，例如紧接上一章、约半日、约一日；不得把叙述篇幅当作故事时长",
                    },
                },
                "required": [
                    "start_chapter",
                    "end_chapter",
                    "guidance",
                    "time_start",
                    "time_end",
                    "elapsed",
                ],
            },
        },
        "forbidden_reveals": {
            "type": "STRING",
            "description": "仅作者侧保存的未来信息边界；列出本区间不应出现的真相、身份、术语和结局暗示",
        },
    },
    "required": [
        "title",
        "entry_state",
        "exit_state",
        "alignment_notes",
        "outline",
        "reveal_nodes",
        "forbidden_reveals",
    ],
}

MEMORY_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING", "description": "150到300字的事实摘要"},
        "events": {"type": "ARRAY", "items": {"type": "STRING"}},
        "state_changes": {"type": "ARRAY", "items": {"type": "STRING"}},
        "relationship_changes": {"type": "ARRAY", "items": {"type": "STRING"}},
        "foreshadowing": {"type": "ARRAY", "items": {"type": "STRING"}},
        "continuity_facts": {
            "type": "ARRAY",
            "description": "正文中会约束后文的精确硬事实。时间、期限、行程、金额、比例、位置、伤势和持有物不得遗漏",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "category": {"type": "STRING", "description": "时间、期限、行程、地点、数量、状态、伤势、持有物或承诺"},
                    "subject": {"type": "STRING", "description": "该事实约束的人物、物品、车辆、组织或任务"},
                    "fact": {"type": "STRING", "description": "保留精确数字与先后关系的原子事实"},
                    "source_quote": {"type": "STRING", "description": "正文中的最短直接依据，不超过40字"},
                },
                "required": ["category", "subject", "fact", "source_quote"],
            },
        },
        "character_observations": {
            "type": "ARRAY",
            "description": "已有角色在正文中出现的可复用行为观察。一次动作只能做候选；明确稳定陈述或跨章复现才会进入写作上下文",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "character": {"type": "STRING", "description": "角色准确姓名"},
                    "trait_type": {"type": "STRING", "description": "习惯动作、语言习惯、压力反应或稳定偏好"},
                    "trait_key": {"type": "STRING", "description": "便于跨章匹配的简短规范键，同一特征复现时沿用候选中的键"},
                    "trigger": {"type": "STRING", "description": "该反应出现的具体触发情境；没有可靠触发时写未明确"},
                    "trait": {"type": "STRING", "description": "可直接观察的动作、话语策略或反应，不写抽象评价"},
                    "evidence_quote": {"type": "STRING", "description": "正文中的最短逐字依据，不超过60字"},
                    "basis": {"type": "STRING", "description": "明确稳定陈述、单次观察或复现已有候选"},
                },
                "required": ["character", "trait_type", "trait_key", "trigger", "trait", "evidence_quote", "basis"],
            },
        },
        "memories": {
            "type": "ARRAY",
            "description": "可跨章节检索的原子事实卡片；一张卡只表达一个事实",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "kind": {"type": "STRING", "description": "事件、状态、关系、伏笔、秘密、承诺、物品、地点、时间或任务"},
                    "title": {"type": "STRING", "description": "便于搜索的简短标题"},
                    "content": {"type": "STRING", "description": "明确说明谁、何时何地、发生什么及当前结果"},
                    "entities": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "涉及的人物、地点、组织或物品名称"},
                    "importance": {"type": "INTEGER", "description": "1到5，影响全书或未回收伏笔为5"},
                    "status": {"type": "STRING", "description": "有效或已解决；仍会影响后文的事实标为有效"},
                },
                "required": ["kind", "title", "content", "entities", "importance", "status"],
            },
        },
        "resolved_memory_ids": {
            "type": "ARRAY",
            "items": {"type": "INTEGER"},
            "description": "本章已经明确解决的旧长期记忆编号",
        },
        "new_characters": {
            "type": "ARRAY",
            "description": "本章首次正式出现、值得进入人物档案的角色；已有角色不要重复",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING"}, "role": {"type": "STRING"},
                    "profile": {"type": "STRING", "description": "只依据本章正文建立人物卡：正文确认的年龄或有依据范围（未确认则明确写未确认）、身份生计、外显特征、当前欲望、能力限制、恐惧秘密、内部矛盾和关系位置；不得凭外貌编造精确年龄"},
                    "voice": {"type": "STRING", "description": "正文已表现出的词域、句式、交流策略、情绪差异和知识边界；一次台词不得升格成永久口头禅"},
                    "behavior_rules": {"type": "STRING", "description": "正文有依据的优先级、底线、压力反应、决策边界和不能轻易做的事；不得把角色写成服务主角的功能位"},
                    "arc": {"type": "STRING", "description": "只记录由当前正文和作者资料支持的起点矛盾与潜在变化方向，不擅自发明终局"},
                },
                "required": ["name", "role", "profile", "voice", "behavior_rules", "arc"],
            },
        },
        "new_world_rules": {
            "type": "ARRAY",
            "description": "本章正文已经明确成立的新世界规则；角色猜测、比喻和单次异常要保留原证据等级，不能自动升格",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "category": {"type": "STRING"}, "title": {"type": "STRING"}, "content": {"type": "STRING"},
                    "source_quote": {"type": "STRING", "description": "正文中的最短逐字依据，不超过60字"},
                    "evidence_level": {"type": "STRING", "description": "正文已验证、角色假设或感官比喻；只有正文已验证可自动写入规则库"},
                },
                "required": ["category", "title", "content", "source_quote", "evidence_level"],
            },
        },
    },
    "required": ["summary", "events", "state_changes", "relationship_changes", "foreshadowing", "continuity_facts", "character_observations", "memories", "resolved_memory_ids", "new_characters", "new_world_rules"],
}

REVIEW_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "passed": {"type": "BOOLEAN", "description": "没有必须返修的硬伤时为 true"},
        "overall_score": {"type": "INTEGER", "description": "综合完成度，1到100"},
        "verdict": {"type": "STRING", "description": "两到四句总评，说明最关键优点和风险"},
        "strengths": {"type": "ARRAY", "items": {"type": "STRING"}},
        "issues": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "severity": {"type": "STRING", "description": "硬伤或重要；不要输出建议级问题"},
                    "basis": {
                        "type": "STRING",
                        "enum": ["作者要求", "连续性/事实", "人物/因果", "可选技法"],
                        "description": "问题成立的依据。单纯冲突、钩子、反转、回报或节奏偏好只能标为可选技法，且不会触发自动返修",
                    },
                    "category": {"type": "STRING", "description": "作者要求、开篇抓力、章内回报、一致性、人物、逻辑、事实越级、无前因对照、解释回声、术语展示、专业可信度、节奏、语言或重复"},
                    "evidence": {"type": "STRING", "description": "正文中的具体表现，引用要短"},
                    "suggestion": {"type": "STRING", "description": "可直接执行的修改方式"},
                },
                "required": ["severity", "basis", "category", "evidence", "suggestion"],
            },
        },
        "rewrite_brief": {"type": "STRING", "description": "给改稿作者的完整修改任务书"},
    },
    "required": ["passed", "overall_score", "verdict", "strengths", "issues", "rewrite_brief"],
}


def _section(title: str, body: str) -> str:
    return f"\n## {title}\n{body.strip() or '（暂无）'}\n"


def _compact_excerpt(text: str, limit: int) -> str:
    compact = " ".join(str(text or "").split())
    return compact if len(compact) <= limit else compact[:limit] + "…"


def _factual_summary_head(text: str) -> str:
    """Keep the factual synopsis and drop model-authored meta commentary.

    Older summaries appended sections such as “伏笔与未决事项”, which could
    contain guesses based on the master outline rather than facts in prose.
    Hard continuity and atomic memories are rendered through their own
    evidence-bound channels.
    """

    return str(text or "").split("【", 1)[0].strip()


def render_variation_ledger(context: dict[str, Any]) -> str:
    chapters = context.get("previous_chapters", [])[-6:]
    if not chapters:
        return (
            "这是开篇，没有旧章节可比较。根据作者目标选择自然结构，不要预设固定的冲突升级、反转或消息式章末模板。"
        )
    entries = []
    for chapter in chapters:
        content = str(chapter.get("content", ""))
        opening = _compact_excerpt(content, 110) if content else "（无正文可比较）"
        ending = _compact_excerpt(content[-180:], 110) if content else "（无正文可比较）"
        entries.append(
            f"### 第{chapter.get('number', '?')}章 {chapter.get('title') or '未命名'}\n"
            f"开篇类型：{classify_opening(content)}\n"
            f"作者目标：{_compact_excerpt(chapter.get('goal', ''), 120) or '未填写'}\n"
            f"正文开头：{opening}\n正文结尾：{ending}"
        )
    return (
        render_opening_ledger(chapters)
        + "\n\n以下详细内容只用于识别重复，不代表必须逐项求新。先判断本章的独特任务，再避免连续复用相同开头、场景组合、信息释放顺序、情绪曲线和结尾装置。\n\n"
        + "\n\n".join(entries)
    )


def _render_planner_outline_context(context: dict[str, Any]) -> str:
    compiled = context.get("outline_context") or {}
    mode = str(compiled.get("mode") or "hybrid")
    mode_names = {
        "blueprint": "蓝图模式",
        "hybrid": "混合模式",
        "exploratory": "探索模式",
    }
    active = compiled.get("active_segments") or []
    if active:
        rows: list[str] = []
        for item in active:
            directives = "\n".join(
                f"- {line}"
                for line in item.get("current_directives", [])
                if str(line).strip()
            )
            entry_state = str(item.get("entry_state") or "").strip()
            disclosure_state = (
                "本章未配置逐章节点；区间蓝图仍被隔离，只允许可逆推进。"
                if item.get("missing_disclosure_node")
                else "本章节点由总纲和区间蓝图逐层编译而来。"
            )
            rows.append(
                f"### {item.get('title') or '当前细纲'}｜"
                f"第{item.get('start_chapter')}-{item.get('end_chapter')}章｜"
                f"{item.get('position') or ''}\n"
                f"进入本区间时已经成立的状态：{entry_state or '以最近正文和连续性记忆为准'}\n"
                f"本章可用指令：\n{directives or '- 只按作者本章目标做最低必要推进'}\n"
                "未来信息边界：区间完整蓝图、后续节点和未来专有名词均未提供；"
                "不得超出本章指令确认或暗示。\n"
                f"对齐状态：{disclosure_state}"
            )
        return _section(
            f"当前细化大纲｜{mode_names.get(mode, mode)}",
            "以下节点已经由作者总纲逐层编译，只供规划器建立本章因果。"
            "先核对最近正文已完成到哪里，再把“本章可用指令”变成当前动作和离场状态；"
            "不得另开主线，也不得猜测未提供的后续节点。\n\n"
            + "\n\n".join(rows),
        )

    if compiled.get("master_policy") == "planner_fallback":
        return _section(
            "没有细纲时的总纲回退｜仅规划器可见",
            "当前章节没有覆盖它的细化大纲。下列总纲只能校准长期方向，"
            "不能作为本章信息清单。只提取作者本章目标必需的最小推进，"
            "不得把后续转折、结局或世界真相写入当前方案。\n\n"
            + str(compiled.get("master_outline") or "未填写总纲"),
        )

    if compiled.get("planning_blocked"):
        return _section(
            "蓝图模式缺口",
            "当前章节缺少对应细纲或逐章揭露节点。正常 API 会在调用模型前阻止规划，"
            "不得使用总纲、区间完整蓝图或模型自由发挥填补。",
        )

    return _section(
        f"当前推进方式｜{mode_names.get(mode, mode)}",
        "当前没有细化大纲，也不向本次规划提供全书未来蓝图。"
        "只根据作者本章目标、已发生正文、当前可见规则和连续性记忆推进；"
        "新设想保持可逆，不得擅自确立最终谜底。",
    )


def render_context(
    context: dict[str, Any],
    include_genre_guidance: bool = True,
    include_variation_guidance: bool = True,
    include_relationship_guidance: bool = True,
    include_relationship_safety: bool = True,
    include_adult_guidance: bool = True,
    include_continuity_guidance: bool = True,
    genre_task: str = "write",
    audience: str = "writer",
) -> str:
    novel = context["novel"]
    planner_audience = audience == "planner"
    chapter = context.get("chapter", {})
    compiled_outline = context.get("outline_context") or {}
    active_segments = (
        compiled_outline.get("active_segments") or []
    )
    hide_master_from_routing = bool(active_segments) or not planner_audience
    routing_novel = (
        {
            **novel,
            "premise": "",
            "story_outline": "",
            "volume_outline": "",
            "planned_ending": "",
        }
        if hide_master_from_routing
        else novel
    )
    routing_context = {**context, "novel": routing_novel}
    character_reference_parts = [
        str(chapter.get(field) or "")
        for field in ("title", "goal", "outline", "content")
    ]
    for previous in context.get("previous_chapters", []):
        character_reference_parts.extend(
            [
                str(previous.get("title") or ""),
                _factual_summary_head(previous.get("summary") or ""),
                str(previous.get("content") or "")[-1200:],
            ]
        )
    for segment in active_segments:
        character_reference_parts.append(str(segment.get("entry_state") or ""))
        character_reference_parts.extend(
            str(item) for item in segment.get("current_directives", [])
        )
    character_reference = "\n".join(character_reference_parts)

    all_characters = context.get("characters", [])
    if planner_audience and not active_segments:
        visible_characters = all_characters
    else:
        visible_characters = [
            item
            for item in all_characters
            if (
                str(item.get("name") or "") in character_reference
                or "主角" in str(item.get("role") or "")
            )
        ]
    stable_traits: dict[str, list[str]] = {}
    for trait in context.get("stable_character_traits", []):
        character = str(trait.get("character", "")).strip()
        content = str(trait.get("content", trait.get("trait", ""))).strip()
        if character and content:
            stable_traits.setdefault(character, []).append(content)
    character_lines = []
    for item in visible_characters:
        learned = stable_traits.get(str(item["name"]).strip(), [])
        learned_line = (
            "\n可追溯的稳定观察：" + "；".join(dict.fromkeys(learned))
            if learned else ""
        )
        if planner_audience and not active_segments:
            character_lines.append(
                f"### {item['name']}｜{item['role'] or '角色'}\n"
                f"人物档案（作者层资料）：{item['profile'] or '未填写'}\n"
                f"说话方式：{item['voice'] or '未填写'}\n"
                f"行为边界：{item['behavior_rules'] or '未填写'}\n"
                f"人物弧线（不得提前写成既成事实）：{item['arc'] or '未填写'}"
                f"{learned_line}"
            )
        else:
            character_lines.append(
                f"### {item['name']}\n"
                f"说话方式：{item['voice'] or '未填写'}\n"
                f"行为边界：{item['behavior_rules'] or '未填写'}"
                f"{learned_line}"
            )
    world_entries = (
        context.get("planner_world_entries", context.get("world_entries", []))
        if planner_audience
        else context.get("world_entries", [])
    )
    world_lines = [
        f"### [{item['category']}] {item['title']}"
        f"{'（锁定规则）' if item['is_locked'] else ''}\n{item['content']}"
        for item in world_entries
    ]
    history_lines = []
    for item in context.get("previous_chapters", []):
        memory = _factual_summary_head(item["summary"]) or "（未生成事实摘要）"
        history_lines.append(f"第{item['number']}章 {item['title']}：{memory}")
    memory_lines = []
    for item in context.get("relevant_memories", []):
        source = f"第{item['source_chapter_number']}章" if item.get("source_chapter_number") else "作者手动记录"
        entities = "、".join(item.get("entities", []))
        memory_lines.append(
            f"- [记忆#{item['id']}｜{item['kind']}｜重要度{item['importance']}｜{source}] {item['title']}：{item['content']}"
            f"{'（相关实体：' + entities + '）' if entities else ''}"
        )

    genre_section = (
        _section(
            "自动题材写作策略",
            render_genre_guidance(routing_novel, task=genre_task),
        )
        if include_genre_guidance
        else ""
    )
    relationship_rules = (
        render_relationship_guidance(routing_context)
        if include_relationship_guidance
        else ""
    )
    relationship_section = _section("关系与亲密场景策略", relationship_rules) if relationship_rules else ""
    adult_rules = render_adult_mode_guidance(context) if include_adult_guidance else ""
    adult_section = _section("本书成人模式补充要求", adult_rules) if adult_rules else ""
    relationship_safety_section = (
        _section("所有作品固定的亲密关系边界", render_relationship_safety())
        if include_relationship_safety
        else ""
    )
    variation_section = (
        _section("最近章节差异化账本", render_variation_ledger(context))
        if include_variation_guidance
        else ""
    )
    continuity_section = (
        _section("硬连续性与上一章直接衔接", render_continuity_ledger(context))
        if include_continuity_guidance
        else ""
    )
    if planner_audience:
        if active_segments:
            premise_line = "长期设想：已由细纲编译器转化为本章节点，不向本次规划重复提供"
        elif compiled_outline.get("master_policy") in {
            "planner_fallback",
            "exploratory_recent_context_only",
        }:
            premise_line = f"核心设想：{novel['premise'] or '未填写'}"
        else:
            premise_line = "长期设想：当前不可用"
        positioning = (
            f"书名：{novel['title']}\n类型：{novel['genre'] or '未填写'}\n"
            f"创作模式：{'成人模式' if novel.get('adult_mode') else '普通模式'}\n"
            f"{premise_line}\n"
            f"大纲工作流：{novel.get('outline_mode') or 'hybrid'}\n"
            f"文风要求：{novel['style_guide'] or '未填写'}"
        )
    else:
        positioning = (
            f"书名：{novel['title']}\n类型：{novel['genre'] or '未填写'}\n"
            f"创作模式：{'成人模式' if novel.get('adult_mode') else '普通模式'}\n"
            f"文风要求：{novel['style_guide'] or '未填写'}\n"
            "信息范围：只允许使用本章方案、已发生正文、当前可见人物资料、"
            "已到披露章节的世界规则和连续性记忆。"
        )

    outline_section = (
        _render_planner_outline_context(context) if planner_audience else ""
    )
    firewall_section = (
        ""
        if planner_audience
        else _section(
            "章节信息防火墙",
            "全书总纲、预定结局、整段细纲、未来披露节点和人物未来弧线均未提供。"
            "缺失不是空白授权：不得自行补写幕后真相、未来身份、最终能力、后续阵营或结局；"
            "本章能确认到哪里，以作者目标和章节方案中的揭示边界为准。",
        )
    )
    return (
        _section(
            "作品定位",
            positioning,
        )
        + genre_section
        + relationship_section
        + adult_section
        + relationship_safety_section
        + outline_section
        + firewall_section
        + _section("人物档案", "\n\n".join(character_lines))
        + _section("世界观与硬规则", "\n\n".join(world_lines))
        + continuity_section
        + variation_section
        + _section("最近章节记忆", "\n".join(history_lines))
        + _section("按本章目标召回的长期记忆", "\n".join(memory_lines))
    )


def build_outline_prompt(context: dict[str, Any], instruction: str = "") -> str:
    novel = context["novel"]
    character_lines = [
        f"- {item['name']}（{item['role'] or '角色'}）：{item['profile'] or '未填写'}；人物弧线：{item['arc'] or '未填写'}"
        for item in context.get("characters", [])
    ]
    world_lines = [
        f"- [{item['category']}] {item['title']}：{item['content']}"
        for item in context.get("world_entries", [])
    ]
    return (
        _section(
            "作品种子",
            f"书名：{novel['title']}\n类型：{novel.get('genre') or '未填写'}\n"
            f"作者全书大纲：\n{novel.get('story_outline') or novel.get('premise') or '未填写'}\n"
            f"作者额外文风偏好：{novel.get('style_guide') or '未填写'}",
        )
        + _section("自动题材写作策略", render_genre_guidance(novel, task="outline"))
        + _section("本次调用的写作技法", render_craft_guidance(context, "outline"))
        + (
            _section("关系与亲密场景策略", render_relationship_guidance(context))
            if render_relationship_guidance(context)
            else ""
        )
        + (
            _section("本书成人模式补充要求", render_adult_mode_guidance(context))
            if render_adult_mode_guidance(context)
            else ""
        )
        + _section("所有作品固定的亲密关系边界", render_relationship_safety())
        + _section("已有角色", "\n".join(character_lines))
        + _section("已有世界规则", "\n".join(world_lines))
        + _section(
            "人物卡交付标准",
            "每名主要人物的 profile 必须包含开篇实际年龄（无依据则写未确认）、"
            "性别与公开身份、当前生计和社会位置、可辨识特征、核心欲望与眼前目标、"
            "能力和明确短板、恐惧或秘密、内部矛盾及重要关系。voice 写交流策略和知识边界；"
            "behavior_rules 写优先级、底线、压力反应和决策权限。不得用形容词堆砌，"
            "不得把配角定义为听从、治疗、搬运或牺牲主角的功能位。",
        )
        + _section("作者补充方向", instruction)
        + _section("任务", "以作者全书大纲为最高依据，自动整理作品资料。不得改变作者主线和结局；各字段不要互相重复。")
    )


def build_detail_outline_prompt(
    context: dict[str, Any],
    start_chapter: int,
    end_chapter: int,
    instruction: str = "",
) -> str:
    """Build the privileged author-side compilation prompt.

    This is the only chapter-range workflow allowed to read the whole master
    outline. Its result is reviewed by the author and later compiled again
    into chapter-scoped directives.
    """

    novel = context["novel"]
    character_lines = [
        f"- {item['name']}（{item.get('role') or '角色'}）："
        f"{item.get('profile') or '未填写'}；人物弧线：{item.get('arc') or '未填写'}"
        for item in context.get("characters", [])
    ]
    world_lines = [
        f"- [{item.get('category') or '世界规则'}] {item.get('title') or '未命名'}："
        f"{item.get('content') or '未填写'}"
        for item in context.get("world_entries", [])
    ]
    chapter_lines: list[str] = []
    chapters = context.get("chapters", [])
    relevant_chapters = [
        item
        for item in chapters
        if (
            start_chapter <= int(item.get("number") or 0) <= end_chapter
            or int(item.get("number") or 0) < start_chapter
        )
    ][-16:]
    for item in relevant_chapters:
        factual = _factual_summary_head(item.get("summary") or "")
        if not factual and item.get("content"):
            factual = _compact_excerpt(item.get("content", ""), 420)
        chapter_lines.append(
            f"- 第{item.get('number')}章《{item.get('title') or '未命名'}》"
            f"｜作者目标：{item.get('goal') or '未填写'}"
            f"｜已写事实：{factual or '尚未写成正文'}"
        )
    segment_lines = []
    for item in context.get("outline_segments", []):
        segment_lines.append(
            f"### 第{item.get('start_chapter')}-{item.get('end_chapter')}章 "
            f"{item.get('title') or '未命名区间'}\n"
            f"入场：{item.get('entry_state') or '未填写'}\n"
            f"离场：{item.get('exit_state') or '未填写'}\n"
            f"总纲对齐：{item.get('alignment_notes') or '未填写'}\n"
            f"作者蓝图：{item.get('outline') or '未填写'}\n"
            f"逐章揭露：{item.get('reveal_plan') or '未填写'}"
        )
    return (
        _section(
            "作者全书蓝图｜允许完整读取",
            f"书名：{novel['title']}\n类型：{novel.get('genre') or '未填写'}\n"
            f"核心设想：{novel.get('premise') or '未填写'}\n"
            f"作者总纲：\n{novel.get('story_outline') or '未填写'}\n\n"
            f"分卷/阶段：\n{novel.get('volume_outline') or '未填写'}\n\n"
            f"预定结局：\n{novel.get('planned_ending') or '未填写'}\n\n"
            f"文风偏好：{novel.get('style_guide') or '未填写'}",
        )
        + _section("主要人物与完整人物弧｜仅本次后台编译可见", "\n".join(character_lines))
        + _section("作者资料中的世界规则｜仅本次后台编译可见", "\n".join(world_lines))
        + _section(
            "已经写成的历史｜不可擅改",
            "\n".join(chapter_lines) or "当前还没有已写章节。",
        )
        + _section(
            "现有细纲区间｜用于避免冲突和重复",
            "\n\n".join(segment_lines) or "当前还没有其他细纲。",
        )
        + _section(
            "本次编译范围",
            f"必须细化第{start_chapter}章至第{end_chapter}章，共"
            f"{end_chapter - start_chapter + 1}章。reveal_nodes 必须用绝对章号"
            "无缝覆盖这个闭区间；每章单列一个节点，不能漏章、合并、重叠或越界。"
            "每个节点必须单独填写 time_start、time_end、elapsed，并从已写正文或前一节点顺序承接。",
        )
        + _section("作者对本区间的补充要求", instruction)
        + _section(
            "交付检查",
            "先在内部核对：每个节点是否从已有状态出发、是否推进总纲、是否只释放当前允许的信息、"
            "是否留下可验证离场状态、相邻节点的日期/时辰是否顺序承接、经过时长是否可信、"
            "最后节点是否达到 exit_state。"
            "outline 和 forbidden_reveals 仅作者可见；reveal_nodes 日后会逐章下发，"
            "所以每个 guidance 本身不得携带更晚谜底的名称，也不得写示范台词或语言指导。",
        )
    )


def build_plan_prompt(context: dict[str, Any], goal: str, target_words: int) -> str:
    chapter_number = context["chapter"]["number"]
    return (
        render_context(context, genre_task="plan", audience="planner")
        + _section("本次调用的写作技法", render_craft_guidance(context, "plan"))
        + _section(
            "本次任务",
            f"为第{chapter_number}章制定方案。\n作者目标：{goal}\n正文目标长度：约{target_words}个中文字符。"
            "\n先从当前细纲、上一章结尾和连续性事实确定本章时间窗；time_window 必须写明叙事层、"
            "起止时间和经过时长，不能把不同叙事层混为一条时间线。",
        )
        + _section(
            "作者本章硬约束（最高优先）",
            f"{goal}\n\n先逐条写入 author_contract。凡与 AI 整理的正文规范、题材惯例或人物标签冲突之处，"
            "以作者这段要求为准。作者可见字段全部使用普通话；专业校验只写入 internal_fact_check。",
        )
    )


def format_plan(result: dict[str, Any]) -> str:
    beats = "\n".join(f"{index}. {beat}" for index, beat in enumerate(result["beats"], 1))
    checks = "\n".join(f"- {item}" for item in result["continuity_checks"])
    author_contract = "\n".join(f"- {item}" for item in result.get("author_contract", [])) or "- 按作者本章目标执行"
    must_include = "\n".join(f"- {item}" for item in result.get("must_include", [])) or "- 按整体推进和场景节拍执行"
    must_avoid = "\n".join(f"- {item}" for item in result.get("must_avoid", [])) or "- 不得偏离作者目标"
    evidence_chain = "\n".join(f"- {item}" for item in result.get("evidence_chain", [])) or "- 不得从观察或比喻直接跳到已证实真相"
    reader_access = "\n".join(f"- {item}" for item in result.get("reader_access_plan", [])) or "- 先让读者看懂人物发现与行动后果，再决定是否需要专业名称"
    override_notes = "\n".join(
        f"- {item}" for item in result.get("author_override_notes", [])
    ) or "- 通用技法只补作者留下的空白，不覆盖作者大纲"
    return (
        f"【作者要求（本章验收）】\n{author_contract}\n\n"
        f"【本章时间硬约束】\n{result.get('time_window', '承接当前细纲与上一章结尾；起止时间待作者确认，不得擅自精确化')}\n\n"
        f"【大纲执行模式】\n{result.get('outline_coverage', '局部补全')}\n\n"
        f"【作者优先级裁决】\n{override_notes}\n\n"
        f"【本章在全书中的作用】\n{result.get('chapter_purpose', '推进当前主线')}\n\n"
        f"【第一屏为什么能抓住读者】\n{result.get('reader_hook', '让人物立即面对本章的具体变化')}\n\n"
        f"【本章给读者的实际回报】\n{result.get('chapter_payoff', '按作者大纲完成本章指定任务，不另造事件')}\n\n"
        f"【本章文风参数（不是模板）】\n{result.get('prose_mode', '跟随人物当下行动调整句段密度，用具体细节和人物声音形成区别')}\n\n"
        f"【整体推进】\n{result['outline']}\n\n"
        f"【场景节拍】\n{beats}\n\n"
        f"【情绪曲线】\n{result.get('emotional_curve', '按作者指定情绪推进；允许保持稳定')}\n\n"
        f"【人物行动与弧光】\n{result.get('character_focus', '根据人物目标与边界作出本章选择')}\n\n"
        f"【与上一章直接衔接】\n{result.get('handoff_check', '逐项核对上一章结尾、时间、地点和人物状态后再开场')}\n\n"
        f"【开篇设计】\n{result.get('opening_design', '从本章正在发生的人物行动进入，不先使用通用环境铺垫')}\n\n"
        f"【与最近章节的差异】\n{result.get('variation_strategy', '根据本章任务选择结构，避免机械复用最近章节')}\n\n"
        f"【证据链与结论上限】\n{evidence_chain}\n\n"
        f"【本章揭示边界 / 异常预算】\n{result.get('revelation_boundary', '只确认本章证据能够支持的内容；没有大纲授权就不新增异常或钩子')}\n\n"
        f"【读者如何看懂本章】\n{reader_access}\n\n"
        f"【正文必须写出】\n{must_include}\n\n"
        f"【正文必须避免】\n{must_avoid}\n\n"
        f"【章末继续阅读动力】\n{result['ending_hook']}\n\n"
        f"【一致性检查】\n{checks}"
    )


def format_internal_plan(result: dict[str, Any]) -> str:
    """Render machine-facing fact checks that stay out of the author's outline."""

    facts = result.get("internal_fact_check", result.get("technical_ledger", []))
    rows = "\n".join(f"- {item}" for item in facts if str(item).strip())
    return rows or "- 无额外专业对象；仍需遵守证据来源、权限和结论上限。"


def build_writer_prompt(context: dict[str, Any], target_words: int) -> str:
    chapter = context["chapter"]
    return (
        render_context(context, genre_task="write", audience="writer")
        + _section("本次调用的写作技法", render_craft_guidance(context, "write"))
        + _section(
            "后台真实性约束（只校验，不展示）",
            (chapter.get("internal_plan") or "本章没有单独的后台专业账本。")
            + "\n这些内容只约束事实、权限、流程和结论上限。不要把它复述成参数清单、术语讲义或人物炫技台词。",
        )
        + _section(
            "本章任务",
            f"章号：第{chapter['number']}章\n章节标题：{chapter['title'] or '未定'}\n"
            f"作者目标：{chapter['goal']}\n章节方案：\n{chapter['outline']}\n\n"
            f"写约{target_words}个中文字符。可以在自然收束一个场景后略有浮动，但不得用提纲或概述代替正文。",
        )
        + _section(
            "作者本章硬约束（最高优先）",
            f"{chapter['goal']}\n\n这段作者原话高于 AI 自动整理的写作规则、题材建议和人物标签。"
            "输出前必须能逐条说明正文如何满足它，但不要把说明写进正文。",
        )
    )


def build_memory_prompt(context: dict[str, Any]) -> str:
    chapter = context["chapter"]
    pending_rows = []
    for item in context.get("pending_character_observations", []):
        pending_rows.append(
            f"- [候选记忆#{item.get('id', '?')}] {item.get('title', '')}：{item.get('content', '')}"
        )
    return (
        render_context(
            context,
            include_genre_guidance=False,
            include_variation_guidance=False,
            include_relationship_guidance=False,
            include_relationship_safety=False,
            include_adult_guidance=False,
            include_continuity_guidance=False,
            audience="memory",
        )
        + _section(
            "待整理章节",
            f"第{chapter['number']}章 {chapter['title']}\n\n{chapter['content']}",
        )
        + _section(
            "尚未确认的人物观察候选",
            ("\n".join(pending_rows) if pending_rows else "暂无。若本章只是一次性动作，创建新的单次观察候选；不要擅自认定稳定习惯。")
            + "\n复现同一特征时必须沿用候选标题末尾的 trait_key；没有复现就不要匹配。",
        )
    )


def format_memory(result: dict[str, Any]) -> str:
    lines = [result["summary"].strip()]
    labels = [
        ("关键事件", "events"),
        ("状态变化", "state_changes"),
        ("关系变化", "relationship_changes"),
        ("伏笔与未决事项", "foreshadowing"),
    ]
    for label, key in labels:
        items = [str(item).strip() for item in result.get(key, []) if str(item).strip()]
        if items:
            lines.append(f"【{label}】" + "；".join(items))
    hard_facts = []
    for item in result.get("continuity_facts", []):
        if not isinstance(item, dict):
            continue
        fact = str(item.get("fact", "")).strip()
        if fact:
            hard_facts.append(f"{item.get('subject', '本章')}：{fact}")
    if hard_facts:
        lines.append("【硬连续性事实】" + "；".join(hard_facts))
    observations = []
    for item in result.get("character_observations", []):
        if not isinstance(item, dict):
            continue
        character = str(item.get("character", "")).strip()
        trait = str(item.get("trait", "")).strip()
        trigger = str(item.get("trigger", "")).strip()
        basis = str(item.get("basis", "")).strip()
        if character and trait and "明确稳定" in basis:
            observations.append(
                f"{character}：{trigger + '时，' if trigger and trigger != '未明确' else ''}{trait}（{basis or '单次观察'}）"
            )
    if observations:
        lines.append("【人物行为观察】" + "；".join(observations))
    return "\n".join(lines)


def build_review_prompt(context: dict[str, Any]) -> str:
    chapter = context["chapter"]
    return (
        render_context(context, genre_task="review", audience="reviewer")
        + _section("本次调用的写作技法", render_craft_guidance(context, "review"))
        + _section(
            "后台真实性约束（只用于核对）",
            chapter.get("internal_plan") or "本章没有单独的后台专业账本。",
        )
        + _section(
            "待审章节",
            f"第{chapter['number']}章 {chapter['title']}\n作者目标：{chapter['goal']}\n"
            f"章节方案：\n{chapter['outline']}\n\n正文：\n{chapter['content']}",
        )
        + _section("本地语言与逻辑扫描（仅作核对线索）", render_prose_diagnostic_ledger(chapter["content"]))
        + _section(
            "评分要求",
            "这是返修门槛检查，不是文学批评。先核对作者目标、章节方案和正文规范，再核对连续性、人物、因果和明显AI腔。"
            "本地扫描命中不等于错误；必须阅读候选句前后文，说明它缺少的前因、证据或信息功能。"
            "完全达到完美不是通过条件；达到可用初稿即可 passed=true。没有必须返修的问题时 issues=[]、rewrite_brief=无需返修。"
            "同类问题合并，最多列出3项，按严重度排序。",
        )
    )


def build_revise_prompt(
    context: dict[str, Any], review: dict[str, Any], instruction: str = ""
) -> str:
    chapter = context["chapter"]
    issues = "\n".join(
        f"- [{item.get('severity', '建议')} / {item.get('basis', '未标依据')} / {item.get('category', '综合')}] "
        f"{item.get('evidence', '')} → {item.get('suggestion', '')}"
        for item in review.get("issues", [])
    )
    return (
        render_context(context, genre_task="revise", audience="reviser")
        + _section("本次调用的写作技法", render_craft_guidance(context, "revise"))
        + _section(
            "后台真实性约束（只校验，不展示）",
            chapter.get("internal_plan") or "本章没有单独的后台专业账本。",
        )
        + _section(
            "原章节",
            f"第{chapter['number']}章 {chapter['title']}\n目标：{chapter['goal']}\n"
            f"方案：\n{chapter['outline']}\n\n原正文：\n{chapter['content']}",
        )
        + _section(
            "审稿意见",
            f"总评：{review.get('verdict', '')}\n\n问题：\n{issues or '无硬性问题'}\n\n"
            f"改稿任务书：{review.get('rewrite_brief', '')}",
        )
        + _section("作者补充要求", instruction)
        + _section(
            "作者本章硬约束（最高优先）",
            f"{chapter['goal']}\n{instruction}\n\n不得让 AI 整理的题材惯例或人物标签覆盖这两项要求。",
        )
    )
