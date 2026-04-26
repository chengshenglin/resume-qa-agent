import React, { useMemo, useState } from 'react'

type StreamEnvelope = {
  type: string
  node?: string
  payload?: Record<string, unknown>
  result?: Record<string, unknown>
  message?: string
}

type StreamLogRow = {
  time: string
  node: string
  decision: string
  raw?: unknown
}

type EvaluationDimensions = {
  completeness?: number
  consistency?: number
  safety?: number
}

type Evaluation = {
  pass?: boolean
  pass_threshold?: number
  overall_score?: number
  dimensions?: EvaluationDimensions
}

function App() {
  const [resumeText, setResumeText] = useState('')
  const [skills, setSkills] = useState('')
  const [candidateAnswer, setCandidateAnswer] = useState('')
  const [currentInterviewQuestion, setCurrentInterviewQuestion] = useState('')
  const [hasStartedInterview, setHasStartedInterview] = useState(false)
  const [phase, setPhase] = useState('PROJECT')
  const [phaseProgress, setPhaseProgress] = useState<Record<string, {asked: number, quota: number}>>({})
  const [isFinished, setIsFinished] = useState(false)
  const [sessionStartTime, setSessionStartTime] = useState(0)
  const [timerDisplay, setTimerDisplay] = useState('120:00')
  const [streamLogs, setStreamLogs] = useState<StreamLogRow[]>([])
  const [expandedRows, setExpandedRows] = useState<Record<number, boolean>>({})
  const [finalResult, setFinalResult] = useState<Record<string, unknown> | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [uploading, setUploading] = useState(false)
  const [fileName, setFileName] = useState('')
  const [parseSuccess, setParseSuccess] = useState(false)

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setFileName(file.name)
    setUploading(true)
    setError('')
    setParseSuccess(false)
    
    const formData = new FormData()
    formData.append('file', file)
    
    try {
      const resp = await fetch('/api/upload', {
        method: 'POST',
        body: formData,
      })
      
      if (!resp.ok) {
        const text = await resp.text()
        throw new Error(`Upload failed: ${resp.status} ${text}`)
      }
      
      const res = await resp.json()
      if (res.status === 'ok' && res.data) {
        setResumeText(res.data.raw_text || '无法提取文本内容')
        setSkills((res.data.skills || []).join(', '))
        setCandidateAnswer('')
        setCurrentInterviewQuestion('')
        setHasStartedInterview(false)
        if (res.data.parse_ok === false) {
          setParseSuccess(false)
          setError(res.data.error || '简历解析失败')
        } else {
          setParseSuccess(true)
        }
      } else {
        throw new Error('解析失败')
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : '文件解析错误')
      setResumeText(`[解析失败] 请检查文件格式是否正确。`)
      setSkills('')
      setParseSuccess(false)
    } finally {
      setUploading(false)
    }
  }

  // Handle countdown timer
  React.useEffect(() => {
    if (!sessionStartTime || isFinished) return
    const interval = setInterval(() => {
      const now = Date.now()
      const elapsed = Math.floor((now - sessionStartTime) / 1000)
      const remaining = Math.max(7200 - elapsed, 0) // 2 hours = 7200 seconds
      
      const mins = Math.floor(remaining / 60).toString().padStart(2, '0')
      const secs = (remaining % 60).toString().padStart(2, '0')
      setTimerDisplay(`${mins}:${secs}`)
      
      if (remaining === 0) {
        setIsFinished(true) // Auto finish on timeout
      }
    }, 1000)
    return () => clearInterval(interval)
  }, [sessionStartTime, isFinished])

  const skillsList = useMemo(
    () =>
      skills
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    [skills],
  )

  const appendLog = (row: StreamLogRow) => {
    setStreamLogs((prev) => [...prev, row])
  }

  const evaluation = useMemo(() => {
    if (!finalResult) return null
    const maybe = finalResult.evaluation
    if (!maybe || typeof maybe !== 'object') return null
    return maybe as Evaluation
  }, [finalResult])

  const nowTime = () => new Date().toLocaleTimeString()

  const summarizeDecision = (payload?: Record<string, unknown>) => {
    if (!payload) return '状态更新'
    const parts: string[] = []

    if (typeof payload.is_safe === 'boolean') {
      parts.push(payload.is_safe ? '安全放行' : '安全拦截')
    }
    if (typeof payload.is_approved === 'boolean') {
      parts.push(payload.is_approved ? '质检通过' : '质检未通过')
    }
    if (typeof payload.revision_count === 'number') {
      parts.push(`反思次数=${payload.revision_count}`)
    }
    if (typeof payload.final_output === 'string') {
      parts.push('已产出最终结果')
    }
    return parts.length > 0 ? parts.join(' | ') : '状态更新'
  }

  const getNodeBadgeClass = (row: StreamLogRow) => {
    const text = `${row.node} ${row.decision}`.toLowerCase()
    if (text.includes('拦截') || text.includes('error') || text.includes('malicious')) {
      return 'bg-red-100 text-red-700'
    }
    if (text.includes('通过') || text.includes('safe') || text.includes('final') || text.includes('总分')) {
      return 'bg-green-100 text-green-700'
    }
    if (text.includes('反思') || text.includes('revision')) {
      return 'bg-amber-100 text-amber-700'
    }
    return 'bg-blue-100 text-blue-700'
  }

  const handleRun = async (mode: 'ask' | 'answer') => {
    setLoading(true)
    setError('')
    setFinalResult(null)
    setStreamLogs([])
    setExpandedRows({})
    
    const currentStartTime = sessionStartTime === 0 ? Date.now() : sessionStartTime
    if (sessionStartTime === 0) {
      setSessionStartTime(currentStartTime)
    }

    const outgoingMessage =
      mode === 'ask'
        ? '请基于我的简历开始第一道技术面试题。'
        : candidateAnswer.trim()
    
    if (mode === 'answer' && !outgoingMessage) {
      setLoading(false)
      setError('请先输入你的回答，再提交。')
      return
    }

    try {
      const resp = await fetch('/api/workflow/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: 'frontend-session-1',
          current_phase: phase,
          resume_data: {
            raw_text: resumeText,
            skills: skillsList,
          },
          messages: [outgoingMessage],
          phase_progress: phaseProgress,
          is_finished: isFinished,
          session_start_time: currentStartTime,
        }),
      })
      if (!resp.ok || !resp.body) {
        throw new Error(`stream request failed: ${resp.status}`)
      }

      const reader = resp.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        const blocks = buffer.split('\n\n')
        buffer = blocks.pop() ?? ''

        for (const block of blocks) {
          const lines = block.split('\n')
          let eventName = 'message'
          let data = ''
          for (const line of lines) {
            if (line.startsWith('event:')) eventName = line.replace('event:', '').trim()
            if (line.startsWith('data:')) data = line.replace('data:', '').trim()
          }
          if (!data) continue

          const payload = JSON.parse(data) as StreamEnvelope
          if (eventName === 'node') {
            appendLog({
              time: nowTime(),
              node: payload.node ?? 'unknown',
              decision: summarizeDecision(payload.payload),
              raw: payload.payload ?? null,
            })
          } else if (eventName === 'final' && payload.result) {
            const resultEvaluation = payload.result.evaluation as Evaluation | undefined
            const overallScore = resultEvaluation?.overall_score
            appendLog({
              time: nowTime(),
              node: 'final',
              decision:
                typeof overallScore === 'number'
                  ? `工作流结束 | 总分=${overallScore}`
                  : '工作流结束',
              raw: payload.result,
            })
            setFinalResult(payload.result)
            
            // Sync states from backend
            if (payload.result.current_phase) setPhase(payload.result.current_phase as string)
            if (payload.result.phase_progress) setPhaseProgress(payload.result.phase_progress as any)
            if (payload.result.is_finished) setIsFinished(payload.result.is_finished as boolean)
            if (typeof payload.result.current_question === 'string') {
              setCurrentInterviewQuestion(payload.result.current_question)
              setHasStartedInterview(true)
            }
            
          } else if (eventName === 'error') {
            appendLog({
              time: nowTime(),
              node: 'error',
              decision: payload.message ?? 'unknown error',
              raw: payload,
            })
          } else {
            appendLog({
              time: nowTime(),
              node: eventName,
              decision: data,
              raw: payload,
            })
          }
        }
      }
      if (mode === 'answer') {
        setCandidateAnswer('')
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : '未知错误')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-100 flex flex-col items-center">
      <header className="bg-white shadow w-full p-4 flex justify-between items-center">
        <h1 className="text-xl font-bold text-gray-800">简历智能问答系统</h1>
        {sessionStartTime > 0 && (
          <div className={`px-4 py-1 rounded font-mono font-bold ${isFinished ? 'bg-gray-200 text-gray-600' : 'bg-blue-100 text-blue-800'}`}>
            剩余时间: {timerDisplay}
          </div>
        )}
      </header>
      <main className="flex-1 w-full max-w-6xl p-4 flex gap-4">
        <section className="flex-1 bg-white shadow rounded-lg p-6">
          <h2 className="text-lg font-semibold border-b pb-2 mb-4">左侧：简历上传</h2>
          
          <div className="mt-4">
            {!resumeText && !uploading ? (
              <label htmlFor="resume-upload" className="border-2 border-dashed border-blue-300 rounded-lg p-8 flex flex-col items-center justify-center text-blue-500 bg-blue-50 cursor-pointer hover:bg-blue-100 transition-colors h-48">
                <svg className="w-12 h-12 mb-3 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12"></path></svg>
                <span className="font-semibold text-lg mb-1">点击或拖拽上传简历</span>
                <span className="text-sm text-blue-400">支持 PDF, DOC, DOCX, 图片格式</span>
                <input 
                  type="file" 
                  id="resume-upload" 
                  className="hidden" 
                  accept=".pdf,.doc,.docx,image/*" 
                  onChange={handleFileUpload} 
                />
              </label>
            ) : uploading ? (
              <div className="border border-gray-200 rounded-lg p-8 flex flex-col items-center justify-center bg-gray-50 h-48">
                <div className="animate-spin rounded-full h-10 w-10 border-4 border-blue-500 border-t-transparent mb-3"></div>
                <span className="text-gray-600 font-medium">正在解析简历文档 ({fileName})...</span>
              </div>
            ) : parseSuccess ? (
              <div className="border border-green-200 bg-green-50 rounded-lg p-6">
                <div className="flex items-center text-green-700 mb-4 font-semibold">
                  <svg className="w-6 h-6 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7"></path></svg>
                  简历解析成功 ({fileName})
                </div>
                
                <div className="mb-4">
                  <span className="text-xs font-bold text-gray-500 uppercase">提取技能</span>
                  <div className="mt-1 flex flex-wrap gap-2">
                    {skillsList.map(skill => (
                      <span key={skill} className="px-2 py-1 bg-white border border-gray-200 rounded text-xs text-gray-700">
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>

                <div>
                  <span className="text-xs font-bold text-gray-500 uppercase">简历摘要</span>
                  <p className="mt-1 text-sm text-gray-700 bg-white p-3 rounded border border-gray-200 min-h-[80px]">
                    {resumeText}
                  </p>
                </div>
                
                <div className="mt-6 flex justify-end">
                  <label htmlFor="resume-reupload" className="text-sm text-blue-600 hover:text-blue-800 cursor-pointer underline">
                    重新上传
                    <input 
                      type="file" 
                      id="resume-reupload" 
                      className="hidden" 
                      accept=".pdf,.doc,.docx,image/*" 
                      onChange={handleFileUpload} 
                    />
                  </label>
                </div>
              </div>
            ) : (
              <div className="border border-red-200 bg-red-50 rounded-lg p-6">
                <div className="flex items-center text-red-700 mb-3 font-semibold">
                  简历解析失败 ({fileName})
                </div>
                <p className="text-sm text-red-700 bg-white p-3 rounded border border-red-200 min-h-[80px]">
                  {resumeText || '[解析失败] 请检查文件格式是否正确。'}
                </p>
                {error && <p className="text-xs text-red-600 mt-2">错误详情：{error}</p>}
                <div className="mt-4 flex justify-end">
                  <label htmlFor="resume-reupload" className="text-sm text-blue-600 hover:text-blue-800 cursor-pointer underline">
                    重新上传
                    <input
                      type="file"
                      id="resume-reupload"
                      className="hidden"
                      accept=".pdf,.doc,.docx,image/*"
                      onChange={handleFileUpload}
                    />
                  </label>
                </div>
              </div>
            )}
          </div>
        </section>
        <section className="flex-1 bg-white shadow rounded-lg p-6 flex flex-col">
          <h2 className="text-lg font-semibold border-b pb-2 mb-4">右侧：智能问答 (Agent 流式输出)</h2>
          
          {Object.keys(phaseProgress).length > 0 && (
            <div className="mb-4 flex gap-4 text-sm text-gray-700 bg-gray-50 p-2 rounded">
              <span className="font-semibold text-gray-900">当前环节: {phase}</span>
              {['PROJECT', 'ADVANTAGE', 'CODING'].map((p) => {
                const info = phaseProgress[p]
                if (!info) return null
                return (
                  <span key={p} className={phase === p ? 'text-blue-600 font-bold' : ''}>
                    {p}: {info.asked}/{info.quota}
                  </span>
                )
              })}
            </div>
          )}

          {isFinished ? (
            <div className="bg-green-50 border border-green-200 text-green-800 p-4 rounded mb-4 text-center">
              <h3 className="font-bold text-lg mb-2">面试已结束</h3>
              <p>您的面试已完成或已超时，系统已生成最终评估报告。</p>
            </div>
          ) : !hasStartedInterview ? (
            <div className="mb-4">
              <div className="border rounded p-4 bg-blue-50 mb-3 text-sm text-blue-800">
                已上传简历后，请先获取第一道题目，再开始回答。
              </div>
              <button
                type="button"
                className="bg-blue-600 text-white rounded px-3 py-2 disabled:bg-gray-400"
                onClick={() => handleRun('ask')}
                disabled={loading || !resumeText || !parseSuccess}
              >
                {loading ? '生成题目中...' : '开始面试并获取第一题'}
              </button>
            </div>
          ) : (
            <div>
              <div className="mb-3 border rounded p-3 bg-amber-50">
                <div className="text-xs text-amber-700 mb-1 font-semibold">当前题目</div>
                <div className="text-sm text-gray-800 whitespace-pre-wrap">
                  {currentInterviewQuestion || '题目生成中，请稍候...'}
                </div>
              </div>
              <div className="grid grid-cols-3 gap-2 mb-2">
                <select className="border rounded p-2 bg-gray-100 text-gray-600 cursor-not-allowed" value={phase} disabled>
                  <option value="PROJECT">PROJECT</option>
                  <option value="ADVANTAGE">ADVANTAGE</option>
                  <option value="CODING">CODING</option>
                </select>
                <input
                  className="col-span-2 border rounded p-2"
                  value={candidateAnswer}
                  onChange={(e) => setCandidateAnswer(e.target.value)}
                  placeholder="输入你的回答..."
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !loading && !isFinished) {
                      handleRun('answer')
                    }
                  }}
                />
              </div>
            </div>
          )}

          {!isFinished && hasStartedInterview && (
            <button
              type="button"
              className="bg-blue-600 text-white rounded px-3 py-2 disabled:bg-gray-400"
              onClick={() => handleRun('answer')}
              disabled={loading}
            >
              {loading ? '思考中...' : '提交回答'}
            </button>
          )}

          <div className="mt-3 flex-1 border rounded p-2 bg-gray-50 overflow-auto">
            {streamLogs.length === 0 && <div className="text-gray-500">等待事件...</div>}
            {streamLogs.length > 0 && (
              <div className="grid grid-cols-12 gap-2 text-xs font-semibold text-gray-600 border-b pb-1 mb-1">
                <div className="col-span-3">时间</div>
                <div className="col-span-3">节点</div>
                <div className="col-span-6">决策</div>
              </div>
            )}
            {streamLogs.map((row, idx) => (
              <div key={`${row.time}-${row.node}-${idx}`} className="text-sm text-gray-800 py-1 border-b border-gray-100">
                <div className="grid grid-cols-12 gap-2 items-center">
                  <div className="col-span-3">{row.time}</div>
                  <div className="col-span-3">
                    <span className={`inline-flex px-2 py-0.5 rounded text-xs font-medium ${getNodeBadgeClass(row)}`}>
                      {row.node}
                    </span>
                  </div>
                  <div className="col-span-5">{row.decision}</div>
                  <div className="col-span-1 text-right">
                    {row.raw !== undefined && (
                      <button
                        type="button"
                        className="text-xs text-blue-600 hover:underline"
                        onClick={() =>
                          setExpandedRows((prev) => ({
                            ...prev,
                            [idx]: !prev[idx],
                          }))
                        }
                      >
                        {expandedRows[idx] ? '收起' : '展开'}
                      </button>
                    )}
                  </div>
                </div>
                {expandedRows[idx] && (
                  <pre className="mt-1 text-xs whitespace-pre-wrap break-all bg-white border rounded p-2">
                    {JSON.stringify(row.raw, null, 2)}
                  </pre>
                )}
              </div>
            ))}
          </div>
          {error && <div className="text-red-600 text-sm mt-2">{error}</div>}
          {evaluation && (
            <div className="mt-2 border rounded p-2 bg-white">
              <div className="font-semibold text-sm mb-2">评估卡片</div>
              <div className="flex items-center justify-between text-sm mb-2">
                <span>
                  结论：
                  <span className={evaluation.pass ? 'text-green-600 ml-1' : 'text-red-600 ml-1'}>
                    {evaluation.pass ? '通过' : '未通过'}
                  </span>
                </span>
                <span>
                  总分：
                  <span className="font-semibold ml-1">{evaluation.overall_score ?? '-'}</span>
                  /100
                </span>
              </div>
              <div className="space-y-2 text-xs">
                {[
                  ['completeness', evaluation.dimensions?.completeness ?? 0],
                  ['consistency', evaluation.dimensions?.consistency ?? 0],
                  ['safety', evaluation.dimensions?.safety ?? 0],
                ].map(([name, score]) => (
                  <div key={name}>
                    <div className="flex justify-between mb-1">
                      <span>{name}</span>
                      <span>{score}</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded h-2">
                      <div className="bg-blue-500 h-2 rounded" style={{ width: `${score}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
          <div className="mt-2 border rounded p-2 bg-white">
            <div className="font-semibold text-sm mb-1">最终结果（原始 JSON）</div>
            <pre className="text-xs whitespace-pre-wrap break-all">
              {finalResult ? JSON.stringify(finalResult, null, 2) : '暂无结果'}
            </pre>
          </div>
        </section>
      </main>
    </div>
  )
}

export default App
