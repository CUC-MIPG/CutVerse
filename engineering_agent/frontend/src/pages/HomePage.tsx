import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { 
  ArrowRight, Cpu, Layers, Zap, Shield, Globe, ChevronRight, Play,
  FileSpreadsheet, Code, Video, Mail, Database, Bot, Monitor, Workflow,
  MousePointer, Eye, Clock, Repeat, Settings, Users, BarChart3, Lock, Sparkles,
  PanelTop, Split, Infinity, UserCheck, ZapOff, MousePointer2,
  MessageSquare, Search, FolderOpen, BookOpen, Mouse, Keyboard, Navigation,
  MousePointerClick, FormInput, Camera, Terminal, FileCode, Loader2,
  Cloud, Smartphone, ServerCog, Wifi, Send, Github, Mail as MailIcon,
  Download, ExternalLink
} from 'lucide-react';
import { CircuitBackground } from '../components/CircuitBackground';

// 候选词列表（不包含 Any Task）
const OTHER_WORDS = [
  'Office',
  'Engineering', 
  'Research',
  'Marketing',
  'Finance',
  'Design',
  'Sales',
];

// Characters used for glitch/scramble effect
const GLITCH_CHARS = '!@#$%^&*()_+-=[]{}|;:,./<>?ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';

// 生成轮播序列：Any Task → 3个随机词 → Any Task → 循环
function generateRotationSequence(): string[] {
  const shuffled = [...OTHER_WORDS].sort(() => Math.random() - 0.5);
  const selected = shuffled.slice(0, 3);
  return ['Any Task', ...selected];
}

function RotatingText() {
  const [sequence, setSequence] = useState<string[]>(() => generateRotationSequence());
  const [currentIndex, setCurrentIndex] = useState(0);
  const [displayText, setDisplayText] = useState('Any Task');
  const [cursorVisible, setCursorVisible] = useState(true);
  const [isAnimating, setIsAnimating] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteProgress, setDeleteProgress] = useState(0); // 0 to 1
  const [currentIsAnyWork, setCurrentIsAnyWork] = useState(true); // 当前词是否是 Any Task
  const [targetIsAnyWork, setTargetIsAnyWork] = useState(true); // 动画目标是否是 Any Task
  
  // 当前显示的是否是 "Any Task"
  const isAnyWork = sequence[currentIndex] === 'Any Task' && !isAnimating;
  // 删除时用当前词颜色，打字时用目标词颜色
  const useBlueColor = isAnimating ? (isDeleting ? currentIsAnyWork : targetIsAnyWork) : isAnyWork;

  // Cursor blink effect
  useEffect(() => {
    const cursorInterval = setInterval(() => {
      setCursorVisible(prev => !prev);
    }, 530);
    return () => clearInterval(cursorInterval);
  }, []);

  useEffect(() => {
    const animateText = async () => {
      const currentWord = sequence[currentIndex];
      let nextIndex = (currentIndex + 1) % sequence.length;
      
      // 如果回到开头，生成新的序列
      if (nextIndex === 0) {
        const newSequence = generateRotationSequence();
        setSequence(newSequence);
      }
      
      const nextWord = nextIndex === 0 ? 'Any Task' : sequence[nextIndex];
      
      // 设置当前词和目标词的颜色
      setCurrentIsAnyWork(currentWord === 'Any Task');
      setTargetIsAnyWork(nextWord === 'Any Task');
      setIsAnimating(true);
      
      // Phase 1: Quick sweep delete animation
      setIsDeleting(true);
      const deleteSteps = 12;
      for (let i = 0; i <= deleteSteps; i++) {
        setDeleteProgress(i / deleteSteps);
        await new Promise(r => setTimeout(r, 20));
      }
      setDisplayText('');
      await new Promise(r => setTimeout(r, 50));
      setIsDeleting(false);
      setDeleteProgress(0);
      
      // Small pause at empty state
      await new Promise(r => setTimeout(r, 100));
      
      // Phase 2: Type new word with scramble effect
      for (let i = 1; i <= nextWord.length; i++) {
        // Scramble effect: show random chars before the correct char
        const scrambleIterations = 1 + Math.floor(Math.random() * 2);
        for (let s = 0; s < scrambleIterations; s++) {
          const typedPart = nextWord.slice(0, i - 1);
          const scrambleChar = GLITCH_CHARS[Math.floor(Math.random() * GLITCH_CHARS.length)];
          setDisplayText(typedPart + scrambleChar);
          await new Promise(r => setTimeout(r, 12));
        }
        setDisplayText(nextWord.slice(0, i));
        await new Promise(r => setTimeout(r, 30 + Math.random() * 20));
      }
      
      // Final glitch effect on complete word
      for (let g = 0; g < 2; g++) {
        const glitchPos = Math.floor(Math.random() * nextWord.length);
        const glitchedWord = nextWord.slice(0, glitchPos) + 
          GLITCH_CHARS[Math.floor(Math.random() * GLITCH_CHARS.length)] + 
          nextWord.slice(glitchPos + 1);
        setDisplayText(glitchedWord);
        await new Promise(r => setTimeout(r, 25));
      }
      setDisplayText(nextWord);
      
      setCurrentIndex(nextIndex);
      setIsAnimating(false);
    };

    // Any Task 停留更长时间 (4秒)，其他词 2.5秒
    const delay = sequence[currentIndex] === 'Any Task' ? 4000 : 2500;
    
    const interval = setInterval(() => {
      if (!isAnimating) {
        animateText();
      }
    }, delay);

    return () => clearInterval(interval);
  }, [currentIndex, isAnimating, sequence]);

  const isTyping = isAnimating && !isDeleting;

  return (
    <span className="relative inline-block min-w-[280px] md:min-w-[400px] text-left">
      {/* Main text */}
      <span 
        className={`relative bg-clip-text text-transparent ${
          useBlueColor 
            ? 'bg-gradient-to-r from-blue-400 via-cyan-400 to-blue-500' 
            : 'bg-gradient-to-r from-orange-400 via-amber-400 to-orange-500'
        }`}
        style={isDeleting ? {
          // Sweep delete effect: mask from right to left
          clipPath: `inset(0 ${deleteProgress * 100}% 0 0)`,
          opacity: 1 - deleteProgress * 0.3,
        } : undefined}
      >
        {displayText}
      </span>
      
      {/* Typewriter cursor - 颜色与当前文字一致 */}
      <span 
        className={`inline-block w-[3px] h-[0.9em] ml-1 align-middle transition-opacity duration-100 ${
          cursorVisible ? 'opacity-100' : 'opacity-0'
        } ${useBlueColor ? 'bg-blue-400' : 'bg-orange-500'}`}
      />
      
    </span>
  );
}

// Add custom keyframes for the animations
const styleSheet = document.createElement('style');
styleSheet.textContent = `
  @keyframes textGlitch {
    0%, 100% { transform: translate(0); }
    25% { transform: translate(-1px, 1px); }
    50% { transform: translate(1px, -1px); }
    75% { transform: translate(-1px, -1px); }
  }
  
  @keyframes scanLine {
    0% { transform: translateY(-100%); }
    100% { transform: translateY(1000%); }
  }
  
  @keyframes scrollLine {
    0%, 100% { 
      opacity: 0.3;
      transform: scaleY(1);
    }
    50% { 
      opacity: 0.8;
      transform: scaleY(1.3);
    }
  }
  
  @keyframes bounce {
    0%, 100% { transform: translateX(-50%) translateY(0); }
    50% { transform: translateX(-50%) translateY(-8px); }
  }
  
  @keyframes blink {
    0%, 50% { opacity: 1; }
    51%, 100% { opacity: 0; }
  }
  
  @keyframes fadeSlideIn {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: translateY(0); }
  }
  
  .collaborate-msgs::-webkit-scrollbar { display: none; }
  .collaborate-msgs { scrollbar-width: none; -ms-overflow-style: none; }
  
  @keyframes vmScreenGlow {
    0%, 100% { box-shadow: inset 0 0 30px rgba(59, 130, 246, 0.08); }
    50% { box-shadow: inset 0 0 40px rgba(59, 130, 246, 0.15); }
  }
  
  @keyframes deployPulse {
    0%, 100% { opacity: 0.6; }
    50% { opacity: 1; }
  }
  
  @keyframes phoneNotification {
    0% { transform: translateY(4px); opacity: 0; }
    15% { transform: translateY(0); opacity: 1; }
    85% { transform: translateY(0); opacity: 1; }
    100% { transform: translateY(-4px); opacity: 0; }
  }
`;
if (typeof document !== 'undefined' && !document.getElementById('rotating-text-styles')) {
  styleSheet.id = 'rotating-text-styles';
  document.head.appendChild(styleSheet);
}

// Agent Capabilities submenu data
const CAPABILITY_SUBMENUS: Record<string, { title: string; items: { icon: React.ReactNode; label: string }[] }> = {
  'tool-use': {
    title: 'LLM TOOLS',
    items: [
      { icon: <MessageSquare className="w-3.5 h-3.5" />, label: 'Chat' },
      { icon: <Search className="w-3.5 h-3.5" />, label: 'Web Search' },
      { icon: <BookOpen className="w-3.5 h-3.5" />, label: 'RAG' },
      { icon: <FolderOpen className="w-3.5 h-3.5" />, label: 'Filesystem' },
    ],
  },
  'computer-use': {
    title: 'COMPUTER CONTROL',
    items: [
      { icon: <Mouse className="w-3.5 h-3.5" />, label: 'Mouse Control' },
      { icon: <Keyboard className="w-3.5 h-3.5" />, label: 'Keyboard Input' },
      { icon: <Monitor className="w-3.5 h-3.5" />, label: 'Screen Capture' },
    ],
  },
  'browser-use': {
    title: 'BROWSER ACTIONS',
    items: [
      { icon: <Navigation className="w-3.5 h-3.5" />, label: 'Navigate to URL' },
      { icon: <MousePointerClick className="w-3.5 h-3.5" />, label: 'Click Element' },
      { icon: <FormInput className="w-3.5 h-3.5" />, label: 'Fill Form' },
      { icon: <Camera className="w-3.5 h-3.5" />, label: 'Take Screenshot' },
    ],
  },
  'code-use': {
    title: 'CODE EXECUTION',
    items: [
      { icon: <Terminal className="w-3.5 h-3.5" />, label: 'Python' },
      { icon: <FileCode className="w-3.5 h-3.5" />, label: 'JavaScript' },
      { icon: <Code className="w-3.5 h-3.5" />, label: 'Shell Script' },
    ],
  },
};

// Typing animation component for PPT title
function TypingTitle({ text }: { text: string }) {
  const [displayText, setDisplayText] = useState('');
  const [isDeleting, setIsDeleting] = useState(false);
  const [isBold, setIsBold] = useState(false);
  
  useEffect(() => {
    let timeout: NodeJS.Timeout;
    
    if (!isDeleting) {
      // Typing phase
      if (displayText.length < text.length) {
        timeout = setTimeout(() => {
          setDisplayText(text.slice(0, displayText.length + 1));
        }, 80);
      } else {
        // Finished typing, make bold and wait
        setIsBold(true);
        timeout = setTimeout(() => {
          setIsDeleting(true);
        }, 2000);
      }
    } else {
      // Deleting phase
      if (displayText.length > 0) {
        timeout = setTimeout(() => {
          setDisplayText(displayText.slice(0, -1));
        }, 40);
      } else {
        // Finished deleting, reset and restart
        setIsDeleting(false);
        setIsBold(false);
      }
    }
    
    return () => clearTimeout(timeout);
  }, [displayText, isDeleting, text]);
  
  return (
    <div className="text-[11px] text-gray-800 mb-2 text-center h-[14px]">
      <span className={isBold ? 'font-bold' : 'font-normal'}>{displayText}</span>
      <span className="inline-block w-[2px] h-[11px] bg-orange-500 ml-0.5 animate-[blink_0.8s_infinite] align-middle" />
    </div>
  );
}

function CollaborateAnimation() {
  const [inputText, setInputText] = useState('');
  const [messages, setMessages] = useState<Array<{id: number; type: 'user' | 'cua'; text: string; status?: 'thinking' | 'running' | 'completed'}>>([]);
  const [pptTitle, setPptTitle] = useState('');
  const [titleStyle, setTitleStyle] = useState<'normal' | 'bold' | 'bold-colored'>('normal');
  const [showContent, setShowContent] = useState(false);
  const [showChart, setShowChart] = useState(false);
  const [showCursor, setShowCursor] = useState(false);
  const [cursorPos, setCursorPos] = useState({ x: 315, y: 194 });
  const [clickRipple, setClickRipple] = useState(false);
  const [inputCursorVisible, setInputCursorVisible] = useState(true);
  const messagesEndRef = React.useRef<HTMLDivElement>(null);
  const msgIdRef = React.useRef(0);

  // Blink cursor in input
  useEffect(() => {
    const interval = setInterval(() => setInputCursorVisible(v => !v), 530);
    return () => clearInterval(interval);
  }, []);

  // Auto scroll messages (use container scrollTop to avoid scrolling the whole page)
  useEffect(() => {
    const el = messagesEndRef.current?.parentElement;
    if (el) {
      el.scrollTop = el.scrollHeight;
    }
  }, [messages]);

  // Main animation loop
  useEffect(() => {
    let cancelled = false;
    const wait = (ms: number) => new Promise<void>((resolve, reject) => {
      setTimeout(() => cancelled ? reject('x') : resolve(), ms);
    });

    async function typeInput(text: string) {
      for (let i = 1; i <= text.length; i++) {
        if (cancelled) throw 'x';
        setInputText(text.slice(0, i));
        await wait(30 + Math.random() * 25);
      }
    }

    async function typeTitle(text: string) {
      for (let i = 1; i <= text.length; i++) {
        if (cancelled) throw 'x';
        setPptTitle(text.slice(0, i));
        await wait(55 + Math.random() * 20);
      }
    }

    // Helper: send user message with cursor animation
    async function sendMessage(text: string) {
      setShowCursor(true);
      setCursorPos({ x: 430, y: 250 });
      await wait(400);
      await typeInput(text);
      await wait(500);
      setCursorPos({ x: 570, y: 250 });
      await wait(500);
      setClickRipple(true);
      await wait(200);
      setClickRipple(false);
      setInputText('');
      const id = ++msgIdRef.current;
      setMessages(prev => [...prev, { id, type: 'user', text }]);
      setShowCursor(false);
      await wait(600);
      return id;
    }

    // Helper: show CUA action (thinking → action text appears → PPT work → completed)
    async function cuaAction(text: string, work: () => Promise<void>) {
      const id = ++msgIdRef.current;
      // Phase 1: "Thinking..." with spinner
      setMessages(prev => [...prev, { id, type: 'cua', text, status: 'thinking' }]);
      await wait(1500);
      // Phase 2: Action text appears with spinner (PPT hasn't changed yet)
      setMessages(prev => prev.map(m => m.id === id ? { ...m, status: 'running' as const } : m));
      await wait(400);
      // Phase 3: Do the actual PPT work (left side updates now)
      await work();
      await wait(300);
      // Phase 4: Mark completed
      setMessages(prev => prev.map(m => m.id === id ? { ...m, status: 'completed' as const } : m));
      await wait(400);
    }

    async function run() {
      try {
        while (true) {
          // Reset all state
          setInputText('');
          setMessages([]);
          setPptTitle('');
          setTitleStyle('normal');
          setShowContent(false);
          setShowChart(false);
          setShowCursor(false);
          setClickRipple(false);
          msgIdRef.current = 0;

          await wait(1200);

          // === Phase 1: "Help me summarize the Q4 trends in this slide." ===
          await sendMessage('Summarize Q4 trends in this slide');

          // Step 1: Add title → then PPT title appears
          await cuaAction('Adding title', async () => {
            await typeTitle('Q4 Financial Summary');
          });

          // Step 2: Add content → then gray content lines appear
          await cuaAction('Adding content', async () => {
            setShowContent(true);
            await wait(400);
          });

          // Step 3: Add chart → then the bar chart appears
          await cuaAction('Adding chart', async () => {
            setShowChart(true);
            await wait(400);
          });

          await wait(1500);

          // === Phase 2: "Help me optimize the formatting" ===
          await sendMessage('Help me optimize the formatting');

          // Step 1: Bold title → then PPT title becomes bold
          await cuaAction('Bold title', async () => {
            setTitleStyle('bold');
            await wait(400);
          });

          // Step 2: Change color → then PPT title becomes colored
          await cuaAction('Change color', async () => {
            setTitleStyle('bold-colored');
            await wait(400);
          });

          await wait(3500);
        }
      } catch (e) {
        // cancelled
      }
    }

    run();
    return () => { cancelled = true; };
  }, []);

  return (
    <div className="flex flex-col group">
      <div className="relative rounded-md p-5 h-[360px] flex items-center justify-center overflow-hidden transition-all duration-300 hover:shadow-lg hover:shadow-blue-500/5" style={{background: 'radial-gradient(ellipse 170% 180% at 85% 120%, #522d13 0%, #3d2210 25%, #2e1808 40%, #0e0e16 70%, #0d1a2e 100%)'}}>

        <div className="relative flex items-start gap-2.5">
          {/* PPT Window - 4:3 aspect ratio feel */}
          <div className="bg-white rounded-md shadow-xl overflow-hidden w-[400px] h-[270px] flex flex-col">
            <div className="flex items-center px-2 py-1 bg-[#D35230] text-white">
              <div className="w-[45px] flex-shrink-0" />
              <span className="text-[8px] font-medium flex-1 text-center">Quarterly_Report.pptx - PowerPoint</span>
              <div className="flex items-center flex-shrink-0 -mr-1">
                <div className="w-5 h-3 flex items-center justify-center hover:bg-white/10">
                  <div className="w-2 h-px bg-white/70" />
                </div>
                <div className="w-5 h-3 flex items-center justify-center hover:bg-white/10">
                  <div className="w-2 h-2 border border-white/70" />
                </div>
                <div className="w-5 h-3 flex items-center justify-center hover:bg-red-600">
                  <span className="text-[8px] text-white/70 leading-none font-light">×</span>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-3 px-2 py-0.5 bg-[#F3F3F3] border-b border-gray-200 text-[7px] text-gray-600">
              <span className="font-medium">File</span>
              <span>Home</span>
              <span>Insert</span>
              <span>Design</span>
              <span>Transitions</span>
            </div>
            <div className="flex flex-1 bg-[#E8E8E8]">
              <div className="w-[44px] bg-[#F5F5F5] border-r border-gray-300 py-1.5 px-1 space-y-1.5">
                <div className="bg-white border-2 border-orange-500 rounded-sm p-0.5 shadow-sm">
                  <div className="bg-blue-50 h-5 flex items-center justify-center">
                    <span className="text-[4px] text-gray-500">1</span>
                  </div>
                </div>
                <div className="bg-white border border-gray-300 rounded-sm p-0.5">
                  <div className="bg-gray-50 h-5 flex items-center justify-center">
                    <span className="text-[4px] text-gray-400">2</span>
                  </div>
                </div>
                <div className="bg-white border border-gray-300 rounded-sm p-0.5">
                  <div className="bg-gray-50 h-5 flex items-center justify-center">
                    <span className="text-[4px] text-gray-400">3</span>
                  </div>
                </div>
              </div>
              <div className="flex-1 p-2.5 flex items-center justify-center">
                <div className="bg-white shadow-lg w-full h-full rounded-sm p-3 flex flex-col">
                  {/* Animated Title */}
                  <div className="text-[11px] mb-3 text-center h-[16px] flex items-center justify-center">
                    <span className={`transition-all duration-500 ${
                      titleStyle === 'bold-colored' ? 'font-bold text-blue-700' :
                      titleStyle === 'bold' ? 'font-bold text-gray-800' : 'font-normal text-gray-800'
                    }`}>
                      {pptTitle}
                    </span>
                    {pptTitle && titleStyle === 'normal' && (
                      <span className="inline-block w-[2px] h-[11px] bg-blue-500 ml-0.5 animate-[blink_0.8s_infinite]" />
                    )}
                  </div>
                  {/* Slide Content - two-column layout */}
                  <div className="flex-1 flex gap-3">
                    {/* Left: content lines (progressive reveal) */}
                    <div className={`flex-1 flex flex-col justify-between transition-all duration-500 ${showContent ? 'opacity-100' : 'opacity-0'}`}>
                      <div className="space-y-1.5">
                        <div className="h-1.5 bg-gray-300 rounded-full w-full" />
                        <div className="h-1.5 bg-gray-200 rounded-full w-[90%]" />
                        <div className="h-1.5 bg-gray-200 rounded-full w-3/4" />
                      </div>
                      <div className="space-y-1.5">
                        <div className="h-1.5 bg-gray-300 rounded-full w-full" />
                        <div className="h-1.5 bg-gray-200 rounded-full w-[85%]" />
                        <div className="h-1.5 bg-gray-200 rounded-full w-2/3" />
                      </div>
                      <div className="space-y-1.5">
                        <div className="h-1.5 bg-gray-300 rounded-full w-[95%]" />
                        <div className="h-1.5 bg-gray-200 rounded-full w-4/5" />
                      </div>
                    </div>
                    {/* Right: bar chart (progressive reveal) */}
                    <div className={`w-[90px] bg-gradient-to-t from-blue-100 to-blue-50 rounded flex items-end justify-around px-2 pb-2 pt-1 gap-1 transition-all duration-500 ${showChart ? 'opacity-100' : 'opacity-0'}`}>
                      <div className="w-3 bg-blue-400 rounded-t-sm" style={{height: '35%'}} />
                      <div className="w-3 bg-blue-500 rounded-t-sm" style={{height: '55%'}} />
                      <div className="w-3 bg-blue-400 rounded-t-sm" style={{height: '75%'}} />
                      <div className="w-3 bg-blue-600 rounded-t-sm" style={{height: '100%'}} />
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Chat Panel */}
          <div className="bg-[#FAFAFA] rounded-sm shadow-xl overflow-hidden w-[180px] h-[270px] flex flex-col">
            <div className="flex items-center justify-end px-1 py-0.5 border-b border-black/5 bg-white/60">
              <div className="flex items-center">
                <div className="w-4 h-3 flex items-center justify-center">
                  <div className="w-1.5 h-px bg-black/30" />
                </div>
                <div className="w-4 h-3 flex items-center justify-center">
                  <div className="w-1.5 h-1.5 border border-black/30" />
                </div>
                <div className="w-4 h-3 flex items-center justify-center">
                  <span className="text-[8px] text-black/30 leading-none font-light">×</span>
                </div>
              </div>
            </div>
            <div className="collaborate-msgs flex-1 p-2 space-y-1.5 overflow-y-auto">
              {messages.map((msg) => (
                msg.type === 'user' ? (
                  <div key={msg.id} className="flex flex-col items-end" style={{ animation: 'fadeSlideIn 0.3s ease' }}>
                    <div className="px-2 py-1.5 bg-black/[0.04] rounded-sm max-w-[160px]">
                      <span className="text-[8px] text-[#1A1A1A] leading-tight block font-medium">{msg.text}</span>
                    </div>
                  </div>
                ) : (
                  <div key={msg.id} className="flex flex-col items-start" style={{ animation: 'fadeSlideIn 0.3s ease' }}>
                    <div className="flex items-center gap-1.5 px-1.5 py-1 w-[158px]">
                      {msg.status === 'thinking' || msg.status === 'running' ? (
                        <Loader2 className="w-2.5 h-2.5 text-orange-500 animate-spin flex-shrink-0" />
                      ) : (
                        <Code className="w-2.5 h-2.5 text-gray-400 flex-shrink-0" />
                      )}
                      <span className={`text-[8px] font-mono truncate ${
                        msg.status === 'thinking' ? 'text-gray-400 animate-pulse' :
                        msg.status === 'running' ? 'text-gray-600' : 'text-gray-500'
                      }`}>
                        {msg.status === 'thinking' ? 'Thinking...' : msg.text}
                      </span>
                    </div>
                  </div>
                )
              ))}
              
              <div ref={messagesEndRef} />
            </div>
            <div className="p-1.5 pt-0">
              <div className="flex items-center rounded-sm bg-black/[0.04]">
                <div className="flex-1 px-2 py-1.5 text-[8px] font-medium overflow-hidden whitespace-nowrap">
                  {inputText ? (
                    <span className="text-black/70">
                      {inputText}
                      <span className={`inline-block w-[1px] h-[9px] bg-blue-500 ml-px align-middle transition-opacity duration-100 ${inputCursorVisible ? 'opacity-100' : 'opacity-0'}`} />
                    </span>
                  ) : (
                    <span className="text-black/20">Type a message...</span>
                  )}
                </div>
                <div className={`w-5 h-5 m-0.5 rounded-sm flex items-center justify-center transition-all duration-200 ${inputText ? 'bg-blue-500' : 'bg-black/10'}`}>
                  <ArrowRight className={`w-2.5 h-2.5 -rotate-90 ${inputText ? 'text-white' : 'text-black/30'}`} />
                </div>
              </div>
            </div>
          </div>

          {/* Animated Mouse Cursor */}
          {showCursor && (
            <div
              className="absolute pointer-events-none z-20 transition-all duration-500 ease-out"
              style={{ left: cursorPos.x, top: cursorPos.y }}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" className="drop-shadow-md">
                <path d="M5.5 3.21V20.8c0 .45.54.67.85.35l4.86-4.86a.5.5 0 0 1 .35-.15h6.87c.48 0 .72-.58.38-.92L6.35 2.85a.5.5 0 0 0-.85.36Z" fill="#1a1a1a" stroke="#fff" strokeWidth="1.5" />
              </svg>
              {clickRipple && (
                <div className="absolute top-1 left-1 w-5 h-5 rounded-full border-2 border-blue-400 animate-ping opacity-75" />
              )}
            </div>
          )}
        </div>
      </div>
      <h3 className="font-display text-lg font-semibold mt-6 mb-2">Work Together on Any Task</h3>
      <p className="text-sm text-white/50 leading-relaxed">
        Chat with your agent while it controls applications. Ask questions, give commands, collaborate in real-time.
      </p>
    </div>
  );
}

function AgentCapabilitiesMenu() {
  const [hoveredCapability, setHoveredCapability] = useState<string>('tool-use');
  const [isUserControlling, setIsUserControlling] = useState(false);
  const [autoIndex, setAutoIndex] = useState(0);
  const [cursorPos, setCursorPos] = useState({ x: 95, y: 58 }); // Initial position at first item
  const [userCursorPos, setUserCursorPos] = useState({ x: 0, y: 0 });
  const menuContainerRef = React.useRef<HTMLDivElement>(null);
  
  const capabilities = [
    { id: 'tool-use', icon: <Sparkles className="w-4 h-4" />, label: 'Tool Use' },
    { id: 'computer-use', icon: <MousePointer2 className="w-4 h-4" />, label: 'Computer Use' },
    { id: 'browser-use', icon: <PanelTop className="w-4 h-4" />, label: 'Browser Use' },
    { id: 'code-use', icon: <Code className="w-4 h-4" />, label: 'Code Use' },
  ];
  
  // Y positions for each menu item (relative to menu container)
  const itemPositions = [58, 94, 130, 166];
  
  // Auto animation effect
  useEffect(() => {
    if (isUserControlling) return;
    
    const interval = setInterval(() => {
      setAutoIndex((prev) => {
        const next = (prev + 1) % capabilities.length;
        // Update cursor position
        setCursorPos({ x: 95, y: itemPositions[next] });
        // Update hovered capability after cursor moves
        setTimeout(() => {
          setHoveredCapability(capabilities[next].id);
        }, 300);
        return next;
      });
    }, 2000);
    
    return () => clearInterval(interval);
  }, [isUserControlling]);
  
  const currentSubmenu = CAPABILITY_SUBMENUS[hoveredCapability];

  const handleMouseEnter = () => {
    setIsUserControlling(true);
  };
  
  const handleMouseLeave = () => {
    setIsUserControlling(false);
    // Reset to current auto position
    setCursorPos({ x: 95, y: itemPositions[autoIndex] });
  };
  
  const handleMouseMove = (e: React.MouseEvent) => {
    if (!menuContainerRef.current) return;
    const rect = menuContainerRef.current.getBoundingClientRect();
    setUserCursorPos({
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
    });
  };

  return (
    <div className="flex flex-col">
      <div 
        className={`relative rounded-md p-5 h-[360px] flex items-center justify-center overflow-hidden transition-all duration-300 hover:shadow-lg hover:shadow-purple-500/5 ${isUserControlling ? 'cursor-none' : ''}`}
        style={{background: 'radial-gradient(ellipse 255% 180% at -28% 120%, #522d13 0%, #3d2210 25%, #2e1808 40%, #0e0e16 70%, #0d1a2e 100%)'}}
        onMouseEnter={handleMouseEnter}
        onMouseLeave={handleMouseLeave}
        onMouseMove={handleMouseMove}
      >
        
        {/* Menu Container - use flex to keep both menus together */}
        <div ref={menuContainerRef} className="relative flex items-start gap-2">
          {/* Main Menu */}
          <div className="bg-[#FAFAFA] rounded-md shadow-lg border border-black/10 py-2.5 w-[190px]">
            <div className="px-3.5 pt-1 pb-2.5 text-[10px] font-semibold tracking-wider text-black/40">
              AGENT CAPABILITIES
            </div>
            {capabilities.map((cap) => (
              <div
                key={cap.id}
                className={`w-full flex items-center gap-2.5 px-3.5 py-2 text-left text-[13px] transition-colors ${
                  hoveredCapability === cap.id
                    ? 'bg-black/5 text-black/90'
                    : 'text-black/80 hover:bg-black/5'
                }`}
                onMouseEnter={() => isUserControlling && setHoveredCapability(cap.id)}
              >
                <span className={hoveredCapability === cap.id ? 'text-black/70' : 'text-black/60'}>
                  {cap.icon}
                </span>
                <span className="flex-1">{cap.label}</span>
                <span className="text-black/30">›</span>
              </div>
            ))}
          </div>
          
          {/* Submenu */}
          <div className="bg-[#FAFAFA] rounded-md shadow-lg border border-black/10 py-1.5 w-[160px]">
            <div className="px-3.5 py-2 text-[9px] font-semibold tracking-wider text-black/40 border-b border-black/5 mb-1">
              {currentSubmenu.title}
            </div>
            {currentSubmenu.items.map((item, idx) => (
              <div
                key={idx}
                className="w-full flex items-center gap-2.5 px-3.5 py-1.5 text-left text-[12px] text-black/70 hover:bg-black/5"
              >
                <span className="text-black/50">{item.icon}</span>
                <span>{item.label}</span>
              </div>
            ))}
          </div>
          
          {/* Custom Cursor */}
          <div 
            className={`absolute pointer-events-none z-10 ${isUserControlling ? '' : 'transition-all duration-500 ease-out'}`}
            style={{ 
              left: `${isUserControlling ? userCursorPos.x : cursorPos.x}px`, 
              top: `${isUserControlling ? userCursorPos.y : cursorPos.y}px`,
            }}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" className="drop-shadow-md">
              <path 
                d="M5.5 3.21V20.8c0 .45.54.67.85.35l4.86-4.86a.5.5 0 0 1 .35-.15h6.87c.48 0 .72-.58.38-.92L6.35 2.85a.5.5 0 0 0-.85.36Z" 
                fill="#1a1a1a"
                stroke="#fff"
                strokeWidth="1.5"
              />
            </svg>
          </div>
        </div>
      </div>
      <h3 className="font-display text-lg font-semibold mt-6 mb-2">Full Control Over Your Computer</h3>
      <p className="text-sm text-white/50 leading-relaxed">
        Computer control, browser automation, code execution. Pick up where you left off in any app.
      </p>
    </div>
  );
}

export default function HomePage() {
  const scrollContainerRef = React.useRef<HTMLDivElement>(null);

  const scrollToTop = (e: React.MouseEvent) => {
    e.preventDefault();
    scrollContainerRef.current?.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const scrollToSection = (e: React.MouseEvent, sectionId: string) => {
    e.preventDefault();
    const section = document.getElementById(sectionId);
    if (section && scrollContainerRef.current) {
      const containerTop = scrollContainerRef.current.getBoundingClientRect().top;
      const sectionTop = section.getBoundingClientRect().top;
      const offset = scrollContainerRef.current.scrollTop + (sectionTop - containerTop);
      scrollContainerRef.current.scrollTo({ top: offset, behavior: 'smooth' });
    }
  };

  return (
    <div ref={scrollContainerRef} className="h-screen overflow-y-auto overflow-x-hidden bg-[#0A0A0A] text-white font-sans selection:bg-orange-500/20">
      {/* Navigation */}
      <nav className="fixed top-0 left-0 right-0 z-50 bg-[#0A0A0A]/80 backdrop-blur-md border-b border-white/5">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            {/* Logo */}
            <div className="flex items-center gap-3">
              <img src="/useit-logo-no-text.svg" alt="Logo" className="w-6 h-6 opacity-90" />
              <span className="text-[11px] font-mono font-medium tracking-[0.25em] uppercase text-white/60">USEIT</span>
            </div>

            {/* Center Nav */}
            <div className="hidden md:flex items-center gap-8 absolute left-1/2 -translate-x-1/2">
              <a href="#" onClick={scrollToTop} className="text-[11px] font-mono font-medium tracking-[0.15em] uppercase text-white/50 hover:text-white transition-colors cursor-pointer">Home</a>
              <a href="#features" onClick={(e) => scrollToSection(e, 'features')} className="text-[11px] font-mono font-medium tracking-[0.15em] uppercase text-white/50 hover:text-white transition-colors cursor-pointer">Features</a>
              <a href="#download" onClick={(e) => scrollToSection(e, 'download')} className="text-[11px] font-mono font-medium tracking-[0.15em] uppercase text-white/50 hover:text-white transition-colors cursor-pointer">Download</a>
            </div>

            {/* Sign In */}
            <Link
              to="/login"
              className="text-[11px] font-mono font-semibold tracking-[0.15em] uppercase text-white/70 hover:text-white transition-colors"
            >
              Sign In
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative min-h-screen flex items-center pt-16">
        <CircuitBackground color="purple" />
        
        <div className="relative z-10 w-full max-w-7xl mx-auto px-6 lg:px-8">
          <div className="max-w-3xl">
            <div className="mb-6">
              <span className="inline-flex items-center gap-2 px-4 py-1.5 bg-white/5 border border-white/10 rounded-full text-[10px] font-mono font-medium tracking-[0.2em] uppercase text-orange-400">
                <span className="w-1.5 h-1.5 bg-orange-500 rounded-full animate-pulse" />
                Now in Closed Beta
              </span>
            </div>
            
            <h1 className="font-display text-4xl md:text-5xl lg:text-6xl font-extrabold leading-[1.1] tracking-tight mb-8">
              <span className="block text-white/90">Vibe Working IDE for</span>
              <span className="block text-orange-500">
                <RotatingText />
              </span>
            </h1>
            
            <p className="text-xl md:text-2xl lg:text-3xl text-white/50 font-light leading-relaxed tracking-wide mb-12 whitespace-nowrap">
              Effortlessly create, run, and deploy your personal agents.
            </p>
            
            <div className="flex flex-col sm:flex-row items-start gap-4">
              {/* Original: navigate to register page
              <Link
                to="/register"
                className="group flex items-center gap-3 bg-white text-[#0A0A0A] px-8 py-4 text-[11px] font-semibold tracking-[0.15em] uppercase hover:bg-orange-500 hover:text-white transition-all rounded-sm"
              >
                <span>Start Free Trial</span>
                <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
              </Link>
              */}
              <a
                href="#download"
                onClick={(e) => scrollToSection(e, 'download')}
                className="group flex items-center gap-3 bg-white text-[#0A0A0A] px-8 py-4 text-[11px] font-semibold tracking-[0.15em] uppercase hover:bg-orange-500 hover:text-white transition-all rounded-sm cursor-pointer"
              >
                <span>Start Free Trial</span>
                <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
              </a>
              <a href="https://discord.gg/aUmB42vEga" target="_blank" rel="noopener noreferrer" className="group flex items-center gap-3 border border-white/20 px-8 py-4 text-[11px] font-semibold tracking-[0.15em] uppercase text-white/80 hover:border-white/40 hover:text-white transition-all rounded-sm">
                <span>Get Invitation Code</span>
              </a>
            </div>
            
            <div className="mt-16 flex items-center gap-8 md:gap-12">
              <div>
                <div className="text-3xl md:text-4xl font-display font-bold text-white">Local</div>
                <div className="text-[10px] font-mono font-medium tracking-[0.2em] uppercase text-white/40 mt-1">Runs on Your PC</div>
              </div>
              <div className="w-px h-12 bg-white/10" />
              <div>
                <div className="text-3xl md:text-4xl font-display font-bold text-white">5min</div>
                <div className="text-[10px] font-mono font-medium tracking-[0.2em] uppercase text-white/40 mt-1">Quick Setup</div>
              </div>
              <div className="w-px h-12 bg-white/10" />
              <div>
                <div className="text-3xl md:text-4xl font-display font-bold text-white">24/7</div>
                <div className="text-[10px] font-mono font-medium tracking-[0.2em] uppercase text-white/40 mt-1">Always Running</div>
              </div>
            </div>
          </div>
        </div>
        
        {/* Decorative Elements */}
        <div className="absolute bottom-12 left-1/2 -translate-x-1/2 flex flex-col items-center gap-2 text-white/30 animate-[bounce_2s_ease-in-out_infinite]">
          <span className="text-[10px] font-mono tracking-[0.2em] uppercase">Scroll to explore</span>
          <div className="w-px h-8 bg-gradient-to-b from-white/30 to-transparent animate-[scrollLine_1.5s_ease-in-out_infinite]" />
        </div>
      </section>

      {/* Features Section - 3 Steps */}
      <section id="features" className="relative py-32">
        <div className="max-w-6xl mx-auto px-6 lg:px-8">
          {/* Header */}
          <div className="text-center mb-8">
            <span className="text-[10px] font-mono font-medium tracking-[0.25em] uppercase text-orange-500 mb-4 block">Customization</span>
            <h2 className="font-display text-4xl md:text-5xl lg:text-6xl font-bold tracking-tight leading-tight">
              Create Agents with <span className="text-orange-500">Actions</span>, Not Code.
            </h2>
          </div>
          
          {/* Description */}
          <p className="text-center text-white/50 text-lg md:text-xl max-w-4xl mx-auto mb-20 leading-relaxed">
            Don't settle for generic AI. Build an Agent that truly knows your workflow. 
            {/* We provide the complete toolkit to transform simple screen recordings into customized AI agents through advanced analysis and intuitive canvas editing. */}
          </p>
          
          {/* 3 Steps Grid */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            {/* Step 1 */}
            <div className="flex flex-col group">
              {/* Visual Card with Background */}
              <div className="relative rounded-md p-4 mb-6 overflow-hidden h-[220px] flex items-center justify-center transition-all duration-300 hover:shadow-lg hover:shadow-orange-500/5 cursor-pointer" style={{background: 'radial-gradient(ellipse 320% 180% at 160% 120%, #522d13 0%, #3d2210 25%, #2e1808 40%, #0e0e16 70%, #0d1a2e 100%)'}}>
                
                {/* Floating Card - Light Theme */}
                <div className="relative bg-white rounded-md shadow-xl p-4 mx-auto max-w-[240px] transition-transform duration-300 group-hover:scale-[1.02] group-hover:-translate-y-1">
                  {/* Description Label */}
                  <div className="flex items-center gap-1.5 mb-2">
                    <span className="text-xs font-medium text-gray-700">Description</span>
                    <div className="w-3.5 h-3.5 rounded-sm border border-gray-300 flex items-center justify-center">
                      <span className="text-[8px] text-gray-400">i</span>
                    </div>
                  </div>
                  
                  {/* Input Field */}
                  <div className="border border-gray-200 rounded-sm p-3 mb-4">
                    <span className="text-xs text-gray-600 leading-relaxed">Help me get my travel expenses reimbursed.</span>
                  </div>
                  
                  {/* Button (decorative) */}
                  <div className="flex items-center gap-2 bg-gray-900 rounded-sm px-3 py-2 transition-all duration-300 group-hover:bg-orange-500 pointer-events-none">
                    <div className="w-2 h-2 bg-red-500 rounded-full animate-pulse" />
                    <span className="text-[11px] font-medium text-white">Start Recording</span>
                  </div>
                </div>
              </div>
              {/* Text */}
              <h3 className="font-display text-lg font-semibold mb-3">Step 1: Record</h3>
              <p className="text-sm text-white/50 leading-relaxed">
                Simply perform your task while USEIT records your screen. Click, type, navigate—we capture every action you take to understand your workflow.
              </p>
            </div>

            {/* Step 2 */}
            <div className="flex flex-col group">
              {/* Visual Card with Background */}
              <div className="relative rounded-md p-4 mb-6 overflow-hidden h-[220px] flex items-center justify-center transition-all duration-300 hover:shadow-lg hover:shadow-purple-500/5 cursor-pointer" style={{background: 'radial-gradient(ellipse 320% 180% at 50% 120%, #522d13 0%, #3d2210 25%, #2e1808 40%, #0e0e16 70%, #0d1a2e 100%)'}}>
                
                {/* Floating Card - Light Theme */}
                <div className="relative bg-white rounded-md shadow-xl p-4 mx-auto w-[240px] flex flex-col items-center text-center transition-transform duration-300 group-hover:scale-[1.02] group-hover:-translate-y-1">
                  {/* Status Icon */}
                  <div className="w-12 h-12 rounded-md bg-purple-50 flex items-center justify-center mb-3 transition-all duration-300 group-hover:bg-purple-100">
                    <Sparkles className="w-6 h-6 text-purple-600 animate-pulse" />
                  </div>
                  
                  {/* Status Text */}
                  <h4 className="text-xs font-bold text-gray-800 mb-3">Analyzing Your Demo...</h4>
                  
                  {/* Progress Bar */}
                  <div className="w-full flex flex-col gap-1.5">
                    <div className="h-1.5 bg-purple-100 rounded-sm overflow-hidden">
                      <div className="h-full bg-gradient-to-r from-purple-500 to-purple-600 rounded-sm w-[68%] transition-all duration-1000 group-hover:w-[85%]" />
                    </div>
                    <div className="flex justify-between text-[10px] text-purple-600/70 font-medium">
                      <span>Building workflow...</span>
                      <span className="transition-all duration-1000 group-hover:hidden">68%</span>
                      <span className="hidden transition-all duration-1000 group-hover:inline">85%</span>
                    </div>
                  </div>
                </div>
              </div>
              {/* Text */}
              <h3 className="font-display text-lg font-semibold mb-3">Step 2: Analyze</h3>
              <p className="text-sm text-white/50 leading-relaxed">
                Our AI analyzes your recording, identifies patterns, and automatically generates a structured workflow. Watch as your actions transform into an intelligent agent.
              </p>
            </div>

            {/* Step 3 */}
            <div className="flex flex-col group">
              {/* Visual Card with Background */}
              <div className="relative rounded-md p-4 mb-6 overflow-hidden h-[220px] flex items-center justify-center transition-all duration-300 hover:shadow-lg hover:shadow-emerald-500/5 cursor-pointer" style={{background: 'radial-gradient(ellipse 320% 180% at -60% 120%, #522d13 0%, #3d2210 25%, #2e1808 40%, #0e0e16 70%, #0d1a2e 100%)'}}>
                
                {/* Node with Connection Lines */}
                <div className="relative flex items-center justify-center w-full transition-transform duration-300 group-hover:scale-[1.02]">
                  {/* Left Connection Line */}
                  <div className="flex items-center transition-all duration-300 group-hover:w-12">
                    <div className="w-8 h-[2px] bg-gray-300 transition-all duration-300 group-hover:bg-emerald-400" />
                    <div className="w-2 h-2 rounded-full bg-gray-300 -ml-1 transition-all duration-300 group-hover:bg-emerald-400" />
                  </div>
                  
                  {/* Computer Use Node */}
                  <div className="relative bg-white rounded-md shadow-xl mx-2 max-w-[240px] w-full border border-gray-200 overflow-hidden transition-all duration-300 group-hover:border-emerald-300 group-hover:-translate-y-1">
                    {/* Node Header */}
                    <div className="flex items-center gap-2 px-3 py-2 bg-gray-50 border-b border-gray-100 transition-all duration-300 group-hover:bg-emerald-50/50">
                      <div className="w-5 h-5 rounded-sm bg-white border border-gray-200 flex items-center justify-center">
                        <MousePointer className="w-3 h-3 text-gray-600 transition-colors duration-300 group-hover:text-emerald-600" />
                      </div>
                      <span className="text-[10px] font-bold text-gray-800 uppercase tracking-wide">Computer Use</span>
                    </div>
                    {/* Node Body */}
                    <div className="p-3">
                      <div className="text-[9px] font-semibold text-gray-400 uppercase tracking-wider mb-1">Instruction</div>
                      <div className="text-[11px] text-gray-600">Upload receipt</div>
                    </div>
                  </div>
                  
                  {/* Right Connection Line */}
                  <div className="flex items-center transition-all duration-300 group-hover:w-12">
                    <div className="w-2 h-2 rounded-full bg-gray-300 -mr-1 transition-all duration-300 group-hover:bg-emerald-400" />
                    <div className="w-8 h-[2px] bg-gray-300 transition-all duration-300 group-hover:bg-emerald-400" />
                  </div>
                </div>
              </div>
              {/* Text */}
              <h3 className="font-display text-lg font-semibold mb-3">Step 3: Edit</h3>
              <p className="text-sm text-white/50 leading-relaxed">
                Fine-tune your agent using our intuitive canvas editor. Add conditions, modify actions, then deploy with one click. Your agent is ready to work.
              </p>
            </div>
          </div>

        </div>
      </section>

      {/* Collaborate Section */}
      <section id="collaborate" className="relative py-32">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <div className="text-center mb-16">
            <span className="text-[10px] font-mono font-medium tracking-[0.25em] uppercase text-orange-500 mb-4 block">Collaboration</span>
            <h2 className="font-display text-4xl md:text-5xl font-bold tracking-tight">
              Collaborate with <span className="text-orange-500">Your Agents</span>
            </h2>
            <p className="mt-4 text-lg text-white/40 max-w-2xl mx-auto">
            Your agents work alongside you, not just for you.
            </p>
          </div>

          <div className="grid lg:grid-cols-[3fr_2fr] gap-6">
            {/* Left: Collaborate Animation */}
            <CollaborateAnimation />

            {/* Right: Agent Capabilities Menu with Submenu */}
            <AgentCapabilitiesMenu />
          </div>
        </div>
      </section>

      {/* Deploy Section */}
      <section id="deploy" className="relative py-32">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          <div className="text-center mb-16">
            <span className="text-[10px] font-mono font-medium tracking-[0.25em] uppercase text-orange-500 mb-4 block">Deploy</span>
            <h2 className="font-display text-4xl md:text-5xl font-bold tracking-tight">
              Deploy Agents to <span className="text-orange-500">Virtual Environments</span>
            </h2>
            <p className="mt-4 text-lg text-white/40 max-w-2xl mx-auto">
              Run your agents in isolated virtual machines. Monitor and control from anywhere.
            </p>
          </div>

          {/* Two-column layout */}
          <div className="grid lg:grid-cols-[7fr_3fr] gap-6">

            {/* ===== Left: Virtual Machine ===== */}
            <div className="flex flex-col group">
              <div className="relative rounded-md p-5 overflow-hidden flex items-center justify-center transition-all duration-300 hover:shadow-lg hover:shadow-teal-500/5 h-[400px]" style={{background: 'radial-gradient(ellipse 146% 180% at 73% 120%, #522d13 0%, #3d2210 25%, #2e1808 40%, #0e0e16 70%, #0d1a2e 100%)'}}>
                
                {/* Desktop Screenshot */}
                <div className="relative rounded-md shadow-2xl overflow-hidden border border-white/[0.06] max-h-full">
                  <img 
                    src="/useit-studio-screenshot.png" 
                    alt="USEIT Studio — Agent running in virtual machine" 
                    className="max-h-[360px] w-auto h-auto block"
                    draggable={false}
                  />
                </div>
              </div>
              <h3 className="font-display text-lg font-semibold mt-6 mb-2">Isolated Virtual Machines</h3>
              <p className="text-sm text-white/50 leading-relaxed">
                Deploy agents into sandboxed virtual environments. Full desktop access with browser, office apps, and terminal — safely isolated from your local machine.
              </p>
            </div>

            {/* ===== Right: Remote Control (Phone) ===== */}
            <div className="flex flex-col group">
              <div className="relative rounded-md p-5 overflow-hidden flex items-center justify-center transition-all duration-300 hover:shadow-lg hover:shadow-violet-500/5 h-[400px]" style={{background: 'radial-gradient(ellipse 340% 180% at -70% 120%, #522d13 0%, #3d2210 25%, #2e1808 40%, #0e0e16 70%, #0d1a2e 100%)'}}>
                
                {/* Phone Frame */}
                <div className="relative shrink-0" style={{ width: 172 }}>
                  <div className="relative bg-[#1a1a1a] rounded-[28px] p-[6px] shadow-2xl border border-white/[0.08]">
                    {/* Dynamic Island */}
                    <div className="absolute top-[7px] left-1/2 -translate-x-1/2 w-[52px] h-[5px] bg-black rounded-full z-10" />
                    
                    {/* Side buttons */}
                    <div className="absolute -left-[2px] top-[52px] w-[2px] h-[12px] bg-[#2a2a2a] rounded-l" />
                    <div className="absolute -left-[2px] top-[74px] w-[2px] h-[22px] bg-[#2a2a2a] rounded-l" />
                    <div className="absolute -left-[2px] top-[100px] w-[2px] h-[22px] bg-[#2a2a2a] rounded-l" />
                    <div className="absolute -right-[2px] top-[80px] w-[2px] h-[28px] bg-[#2a2a2a] rounded-r" />

                    {/* Screen */}
                    <div className="w-full bg-[#FAF9F6] rounded-[22px] overflow-hidden">
                      <div className="h-[5px] bg-[#FAF9F6]" />
                      <img 
                        src="/useit-studio-mobile-screenshot.png" 
                        alt="USEIT Mobile — Remote agent control" 
                        className="w-full h-auto block"
                        draggable={false}
                      />
                    </div>

                    {/* Home Indicator */}
                    <div className="absolute bottom-[4px] left-1/2 -translate-x-1/2 w-[36px] h-[4px] bg-white/20 rounded-full" />
                  </div>
                </div>
              </div>
              <h3 className="font-display text-lg font-semibold mt-6 mb-2">Control from Anywhere</h3>
              <p className="text-sm text-white/50 leading-relaxed">
                Monitor and command your agents on the go. Send tasks from your phone, watch progress in real-time, and get notified when work is done.
              </p>
            </div>

          </div>
        </div>
      </section>

      {/* How It Works Section - Hidden */}
      {/* <section id="how-it-works" className="relative py-32 bg-[#050505]">
        ...
      </section> */}

      {/* Platform Features Section - Hidden */}
      {/* <section className="relative py-32">
        ...
      </section> */}

      {/* Security Section - Hidden */}
      {/* <section className="relative py-32 bg-[#050505]">
        ...
      </section> */}

      {/* Pricing Section - Hidden */}
      {/* <section id="pricing" className="relative py-32">
        ...
      </section> */}

      {/* Download Section */}
      <section id="download" className="relative py-32">
        <div className="max-w-4xl mx-auto px-6 lg:px-8">
          <div className="text-center mb-16">
            <span className="text-[10px] font-mono font-medium tracking-[0.25em] uppercase text-orange-500 mb-4 block">Get Started</span>
            <h2 className="font-display text-4xl md:text-5xl font-bold tracking-tight">
              Download <span className="text-orange-500">USEIT Studio</span>
            </h2>
            <p className="mt-4 text-lg text-white/40 max-w-2xl mx-auto">
              Install the desktop app to start building AI agents, then control them remotely from any browser.
            </p>
          </div>

          {/* Actions */}
          <div className="flex flex-col items-center gap-6">
            {/* Primary: Windows Download */}
            <a
              href="https://storage.useit.space/UseIt-Studio%20Setup%200.1.0-alpha.30.exe"
              className="group inline-flex items-center justify-center gap-3 bg-orange-600 hover:bg-orange-500 w-80 py-4 rounded-md text-[11px] font-bold tracking-[0.12em] uppercase transition-all duration-300 shadow-lg shadow-orange-600/20 hover:shadow-orange-500/30"
            >
              <svg className="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
                <path d="M0 3.449L9.75 2.1v9.451H0m10.949-9.602L24 0v11.4H10.949M0 12.6h9.75v9.451L0 20.699M10.949 12.6H24V24l-12.9-1.801"/>
              </svg>
              <span>Download for Windows</span>
              <Download className="w-4 h-4 opacity-60" />
            </a>
            <span className="text-xs text-white/25 font-mono">Windows 10+, 64-bit</span>

            {/* Divider */}
            <div className="flex items-center gap-4 w-48">
              <div className="flex-1 h-px bg-white/[0.06]" />
              <span className="text-[10px] text-white/20 font-mono uppercase">or</span>
              <div className="flex-1 h-px bg-white/[0.06]" />
            </div>

            {/* Secondary: Web Remote */}
            <Link
              to="/login"
              className="group inline-flex items-center justify-center gap-2.5 border border-white/10 hover:border-white/25 w-80 py-4 rounded-md text-[11px] font-bold tracking-[0.12em] uppercase text-white/50 hover:text-white/80 transition-all duration-300"
            >
              <Globe className="w-4 h-4" />
              <span>Open Web Remote Control</span>
              <ExternalLink className="w-3.5 h-3.5 opacity-40" />
            </Link>
            <span className="text-[11px] text-white/20">Requires USEIT Studio desktop app installed and running</span>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="relative py-32">
        <div className="max-w-4xl mx-auto px-6 lg:px-8 text-center">
          <h2 className="font-display text-4xl md:text-5xl font-bold tracking-tight mb-6">
            Ready to <span className="text-orange-500">Transform</span><br />
            Your Workflow?
          </h2>
          <p className="text-lg text-white/50 font-light leading-relaxed mb-10">
            Join thousands of professionals already saving hours every week with USEIT.
          </p>
          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            {/* Original: navigate to register page
            <Link
              to="/register"
              className="group flex items-center gap-3 bg-orange-600 hover:bg-orange-500 px-10 py-4 text-[11px] font-semibold tracking-[0.15em] uppercase transition-all rounded-sm"
            >
              <span>Start Free Trial</span>
              <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
            </Link>
            */}
            <a
              href="#download"
              onClick={(e) => scrollToSection(e, 'download')}
              className="group flex items-center gap-3 bg-orange-600 hover:bg-orange-500 px-10 py-4 text-[11px] font-semibold tracking-[0.15em] uppercase transition-all rounded-sm cursor-pointer"
            >
              <span>Start Free Trial</span>
              <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
            </a>
            <Link
              to="/login"
              className="text-[11px] font-mono font-semibold tracking-[0.15em] uppercase text-white/60 hover:text-white transition-colors px-6 py-4"
            >
              Sign in to existing account
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/5 py-8 bg-[#060606]">
        <div className="max-w-7xl mx-auto px-6 lg:px-8">
          {/* Top Row: Logo left, Social icons right */}
          <div className="flex flex-col md:flex-row items-center justify-between gap-5 mb-5">
            <div className="flex items-center gap-3">
              <img src="/useit-logo-no-text.svg" alt="Logo" className="w-6 h-6 opacity-50" />
              <span className="text-xs font-mono font-semibold tracking-[0.25em] uppercase text-white/40">USEIT</span>
            </div>

            {/* Social Icons */}
            <div className="flex items-center gap-5">
              <a href="https://discord.gg/aUmB42vEga" target="_blank" rel="noopener noreferrer" className="text-white/25 hover:text-white/60 transition-colors" title="Discord">
                <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="currentColor">
                  <path d="M20.317 4.37a19.791 19.791 0 0 0-4.885-1.515.074.074 0 0 0-.079.037c-.21.375-.444.864-.608 1.25a18.27 18.27 0 0 0-5.487 0 12.64 12.64 0 0 0-.617-1.25.077.077 0 0 0-.079-.037A19.736 19.736 0 0 0 3.677 4.37a.07.07 0 0 0-.032.027C.533 9.046-.32 13.58.099 18.057a.082.082 0 0 0 .031.057 19.9 19.9 0 0 0 5.993 3.03.078.078 0 0 0 .084-.028 14.09 14.09 0 0 0 1.226-1.994.076.076 0 0 0-.041-.106 13.107 13.107 0 0 1-1.872-.892.077.077 0 0 1-.008-.128 10.2 10.2 0 0 0 .372-.292.074.074 0 0 1 .077-.01c3.928 1.793 8.18 1.793 12.062 0a.074.074 0 0 1 .078.01c.12.098.246.198.373.292a.077.077 0 0 1-.006.127 12.299 12.299 0 0 1-1.873.892.077.077 0 0 0-.041.107c.36.698.772 1.362 1.225 1.993a.076.076 0 0 0 .084.028 19.839 19.839 0 0 0 6.002-3.03.077.077 0 0 0 .032-.054c.5-5.177-.838-9.674-3.549-13.66a.061.061 0 0 0-.031-.03zM8.02 15.33c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.956-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.956 2.418-2.157 2.418zm7.975 0c-1.183 0-2.157-1.085-2.157-2.419 0-1.333.955-2.419 2.157-2.419 1.21 0 2.176 1.096 2.157 2.42 0 1.333-.946 2.418-2.157 2.418z"/>
                </svg>
              </a>
              <a href="https://github.com/UseIt-AI/useit-studio" target="_blank" rel="noopener noreferrer" className="text-white/25 hover:text-white/60 transition-colors" title="GitHub">
                <Github className="w-[18px] h-[18px]" />
              </a>
              <a href="mailto:support@useit.im" className="text-white/25 hover:text-white/60 transition-colors" title="Email">
                <MailIcon className="w-[18px] h-[18px]" />
              </a>
              <div className="relative group/wechat">
                <button className="text-white/25 hover:text-white/60 transition-colors" title="WeChat">
                  <svg className="w-[18px] h-[18px]" viewBox="0 0 24 24" fill="currentColor">
                    <path d="M8.691 2.188C3.891 2.188 0 5.476 0 9.53c0 2.212 1.17 4.203 3.002 5.55a.59.59 0 0 1 .213.665l-.39 1.48c-.019.07-.048.141-.048.213 0 .163.13.295.29.295a.326.326 0 0 0 .167-.054l1.903-1.114a.864.864 0 0 1 .717-.098 10.16 10.16 0 0 0 2.837.403c.276 0 .543-.027.811-.05-.857-2.578.157-4.972 1.932-6.446 1.703-1.415 3.882-1.98 5.853-1.838-.576-3.583-4.196-6.348-8.596-6.348zM5.785 5.991c.642 0 1.162.529 1.162 1.18a1.17 1.17 0 0 1-1.162 1.178A1.17 1.17 0 0 1 4.623 7.17c0-.651.52-1.18 1.162-1.18zm5.813 0c.642 0 1.162.529 1.162 1.18a1.17 1.17 0 0 1-1.162 1.178 1.17 1.17 0 0 1-1.162-1.178c0-.651.52-1.18 1.162-1.18zm5.34 2.867c-1.797-.052-3.746.512-5.28 1.786-1.72 1.428-2.687 3.72-1.78 6.22.942 2.453 3.666 4.229 6.884 4.229.826 0 1.622-.12 2.361-.336a.722.722 0 0 1 .598.082l1.584.926a.272.272 0 0 0 .14.047c.134 0 .24-.111.24-.247 0-.06-.023-.12-.038-.177l-.327-1.233a.582.582 0 0 1-.023-.156.49.49 0 0 1 .201-.398C23.024 18.48 24 16.82 24 14.98c0-3.21-2.931-5.837-7.062-6.122zM14.244 13.5c.535 0 .969.44.969.982a.976.976 0 0 1-.969.983.976.976 0 0 1-.969-.983c0-.542.434-.982.97-.982zm4.842 0c.535 0 .969.44.969.982a.976.976 0 0 1-.969.983.976.976 0 0 1-.969-.983c0-.542.434-.982.97-.982z"/>
                  </svg>
                </button>
                <div className="absolute bottom-full right-0 mb-3 hidden group-hover/wechat:block z-50">
                  <div className="bg-white rounded-lg shadow-2xl p-3 w-52">
                    <img src="/wechat-qr.png" alt="WeChat QR Code" className="w-full h-auto rounded" />
                    <p className="text-[10px] text-gray-500 text-center mt-2 font-medium">微信扫码加入交流群</p>
                  </div>
                  <div className="absolute -bottom-1.5 right-3 w-3 h-3 bg-white rotate-45 shadow-sm" />
                </div>
              </div>
            </div>
          </div>

          {/* Divider */}
          <div className="border-t border-white/5 pt-6 flex flex-col md:flex-row items-center justify-between gap-4">
            <div className="flex items-center gap-6">
              <Link to="/privacy-policy" className="text-[10px] font-mono font-medium tracking-[0.15em] uppercase text-white/30 hover:text-white/50 transition-colors">Privacy Policy</Link>
              <Link to="/terms-of-service" className="text-[10px] font-mono font-medium tracking-[0.15em] uppercase text-white/30 hover:text-white/50 transition-colors">Terms of Service</Link>
              <a href="mailto:support@useit.im" className="text-[10px] font-mono font-medium tracking-[0.15em] uppercase text-white/30 hover:text-white/50 transition-colors">Careers</a>
            </div>
            <div className="text-[10px] font-mono font-medium tracking-wider text-white/20">
              © 2026 USEIT Inc. All rights reserved.
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
