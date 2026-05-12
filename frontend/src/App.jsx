import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  fetchRequirements, createRequirement, startPipeline,
  approveStage, connectWebSocket, fetchPersonas, generateRequirement,
  startGrooming, startDevelopment, groomBatch, resetBoard, triggerCleanup,
} from './api';

/* ── Stage config ───────────────────────────────────── */
const STAGES = [
  { key: 'grooming',     label: '🏗️ Grooming',    icon: '🏗️', color: '#f7c948' },
  { key: 'development',  label: '💻 Development',  icon: '💻', color: '#3b82f6' },
  { key: 'code_review',  label: '🔍 Peer Review',  icon: '🔍', color: '#a78bfa' },
  { key: 'qa',           label: '🧪 Testing',      icon: '🧪', color: '#22c55e' },
  { key: 'deployment',   label: '🔄 CleanUp',      icon: '🔄', color: '#94a3b8' },
  { key: 'done',         label: '✅ Done',          icon: '✅', color: '#94a3b8' },
];

/* Full stage list including hidden requirements for internal lookups */
const ALL_STAGES = [
  { key: 'requirements', label: 'Requirements', icon: '📋', color: '#f59e0b' },
  ...STAGES,
];

const stageIndex = (key) => STAGES.findIndex((s) => s.key === key);
const allStageIndex = (key) => ALL_STAGES.findIndex((s) => s.key === key);

/* ── Helpers ────────────────────────────────────────── */
function timeAgo(ts) {
  if (!ts) return '';
  const d = new Date(ts);
  const now = new Date();
  const sec = Math.floor((now - d) / 1000);
  if (sec < 60) return 'just now';
  if (sec < 3600) return `${Math.floor(sec / 60)}m ago`;
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

/* ── Pipeline Tracker Component ─────────────────────── */
function PipelineTracker({ currentStage, personas, stageCounts }) {
  const ci = stageIndex(currentStage);
  const isPreGrooming = currentStage === 'requirements';
  return (
    <div className="pipeline-tracker" role="progressbar" aria-valuenow={ci} aria-valuemin={0} aria-valuemax={STAGES.length - 1}>
      {STAGES.map((stage, i) => {
        let status = 'pending';
        if (isPreGrooming) {
          status = i === 0 ? 'active' : 'pending';
        } else if (i < ci) {
          status = 'completed';
        } else if (i === ci) {
          status = 'active';
        }
        const persona = personas[stage.key];
        const arn = persona?.arn || '';
        const shortArn = arn ? arn.split('/').pop() : '';
        const count = stageCounts?.[stage.key];
        return (
          <div className="pipeline-step" key={stage.key}>
            {i > 0 && <div className={`step-connector ${i <= ci && !isPreGrooming ? 'completed' : ''}`} />}
            <div className={`step-node ${status}`} title={arn || stage.label}>
              <span className={`step-avatar ${status === 'active' ? 'active' : ''}`}>
                {status === 'completed' ? '✅' : stage.icon}
              </span>
              <span className="step-label">{stage.label}</span>
              {count && (
                <span style={{
                  fontSize: 9, color: status === 'completed' ? '#22c55e' : status === 'active' ? 'var(--accent-blue)' : 'var(--text-muted)',
                  fontWeight: 600,
                }}>
                  {count.done}/{count.total}
                </span>
              )}
              {shortArn && (
                <span style={{
                  fontSize: 8, color: 'var(--text-muted)', fontFamily: 'monospace',
                  maxWidth: 90, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                }}>
                  {shortArn}
                </span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

/* ── Chat Message Component ─────────────────────────── */
function ChatMessage({ event }) {
  const isThinking = event.event_type === 'thinking';
  const isToolCall = event.event_type === 'tool_call';
  const isToolResult = event.event_type === 'tool_result';
  const isError = event.event_type === 'error';

  const stageInfo = ALL_STAGES.find((s) => s.key === event.stage) || ALL_STAGES[0];

  const toolData = event.data || {};
  const toolStr = toolData.tool || '';
  const isBedrock = toolStr.includes('bedrock');

  return (
    <div className="chat-message">
      <div className="chat-avatar" style={{ borderColor: stageInfo.color }}>
        {event.agent_avatar || stageInfo.icon}
      </div>
      <div className="chat-body">
        <div className="chat-header">
          <span className="chat-name">{event.agent_name || 'AI Agent'}</span>
          <span
            className="chat-stage-badge"
            style={{ background: `${stageInfo.color}22`, color: stageInfo.color }}
          >
            {stageInfo.label}
          </span>
          <span className="chat-time">{timeAgo(event.timestamp)}</span>
        </div>

        <div className="chat-text">{event.message}</div>

        {event.agent_arn && (
          <div style={{
            fontSize: 10, color: 'var(--text-muted)', marginTop: 2,
            fontFamily: "'SF Mono', 'Fira Code', monospace",
            background: 'var(--bg-elevated)', padding: '2px 8px',
            borderRadius: 4, display: 'inline-block', wordBreak: 'break-all',
          }}>
            🔗 {event.agent_arn}
          </div>
        )}

        {isThinking && event.thinking && (
          <div className="thinking-bubble">{event.thinking}</div>
        )}

        {(isToolCall || isToolResult) && toolStr && (
          <div className="tool-call-card">
            <div className={`tool-icon ${isBedrock ? 'bedrock' : 'mcp'}`}>
              {isBedrock ? '🧠' : '🔧'}
            </div>
            <div className="tool-info">
              <div className="tool-name">{toolStr}</div>
              {toolData.model && <div className="tool-detail">Model: {toolData.model}</div>}
              {toolData.files != null && <div className="tool-detail">{toolData.files} files</div>}
            </div>
            <span className={`tool-status ${isToolResult ? 'done' : 'running'}`}>
              {isToolResult ? '✓ Done' : '⟳ Running'}
            </span>
          </div>
        )}

        {event.progress_pct > 0 && event.progress_pct < 100 && (
          <div className="progress-bar-container">
            <div className="progress-bar-fill" style={{ width: `${event.progress_pct}%` }} />
          </div>
        )}

        {isError && (
          <div style={{
            background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.3)',
            borderRadius: 8, padding: '8px 12px', marginTop: 6, fontSize: 12, color: '#ef4444',
          }}>
            ⚠️ {event.message}
          </div>
        )}
      </div>
    </div>
  );
}

/* ── Smart Output Renderer ──────────────────────────── */
function OutputRenderer({ stage, data }) {
  if (!data) return <p style={{ color: 'var(--text-muted)' }}>No output yet.</p>;

  if (stage === 'requirements') {
    return (
      <div>
        {data.summary && <p style={{ marginBottom: 10, color: 'var(--text-secondary)' }}>{data.summary}</p>}
        {data.acceptance_criteria && (
          <div>
            <strong style={{ fontSize: 11, color: 'var(--text-muted)' }}>ACCEPTANCE CRITERIA</strong>
            <ul style={{ paddingLeft: 16, marginTop: 6 }}>
              {data.acceptance_criteria.map((ac, i) => (
                <li key={i} style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 4 }}>✅ {ac}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    );
  }

  if (stage === 'grooming' && data.tasks) {
    return (
      <div>
        <div style={{ display: 'flex', gap: 16, marginBottom: 12 }}>
          <div style={{ background: 'rgba(59,130,246,0.1)', padding: '8px 14px', borderRadius: 8 }}>
            <div style={{ fontSize: 20, fontWeight: 700, color: '#3b82f6' }}>{data.total_points || '?'}</div>
            <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Story Points</div>
          </div>
          <div style={{ background: 'rgba(34,197,94,0.1)', padding: '8px 14px', borderRadius: 8 }}>
            <div style={{ fontSize: 20, fontWeight: 700, color: '#22c55e' }}>{data.tasks.length}</div>
            <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Tasks</div>
          </div>
        </div>
        {data.tasks.map((t, i) => (
          <div key={i} style={{
            background: 'var(--bg-elevated)', border: '1px solid var(--border)',
            borderRadius: 8, padding: 10, marginBottom: 6,
          }}>
            <div style={{ fontSize: 12, fontWeight: 600 }}>{t.title}</div>
            <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>{t.description}</div>
            <div style={{ fontSize: 11, color: '#3b82f6', marginTop: 4 }}>
              {t.points} pts {t.assignee_role && `· ${t.assignee_role}`}
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (stage === 'development' && data.files) {
    return (
      <div>
        {data.summary && <p style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 10 }}>{data.summary}</p>}
        {data.files.map((f, i) => (
          <div key={i} style={{ marginBottom: 10 }}>
            <div style={{
              fontSize: 11, fontWeight: 600, color: '#3b82f6',
              background: 'rgba(59,130,246,0.1)', padding: '4px 8px',
              borderRadius: '6px 6px 0 0', fontFamily: 'monospace',
            }}>
              📄 {f.path} <span style={{ color: 'var(--text-muted)' }}>({f.language})</span>
            </div>
            <pre style={{
              background: '#0d1117', padding: 10, borderRadius: '0 0 6px 6px',
              fontSize: 11, overflow: 'auto', maxHeight: 200, border: '1px solid var(--border)',
            }}>
              {f.content}
            </pre>
          </div>
        ))}
      </div>
    );
  }

  if (stage === 'code_review') {
    return (
      <div>
        {data.score != null && (
          <div style={{
            display: 'inline-flex', alignItems: 'center', gap: 8,
            background: data.score >= 7 ? 'rgba(34,197,94,0.1)' : 'rgba(245,158,11,0.1)',
            padding: '6px 14px', borderRadius: 8, marginBottom: 12,
          }}>
            <span style={{ fontSize: 22, fontWeight: 700, color: data.score >= 7 ? '#22c55e' : '#f59e0b' }}>
              {data.score}/10
            </span>
            <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>Quality Score</span>
          </div>
        )}
        {data.issues && data.issues.length > 0 && (
          <div>
            <strong style={{ fontSize: 11, color: 'var(--text-muted)' }}>ISSUES</strong>
            {data.issues.map((issue, i) => (
              <div key={i} style={{
                display: 'flex', gap: 8, padding: '6px 0',
                borderBottom: '1px solid var(--border)', fontSize: 12,
              }}>
                <span style={{
                  color: issue.severity === 'high' ? '#ef4444' : issue.severity === 'medium' ? '#f59e0b' : '#94a3b8',
                  fontWeight: 600, minWidth: 50, textTransform: 'uppercase', fontSize: 10,
                }}>
                  {issue.severity}
                </span>
                <span style={{ color: 'var(--text-secondary)' }}>{issue.message}</span>
              </div>
            ))}
          </div>
        )}
        {data.suggestions && (
          <div style={{ marginTop: 10 }}>
            <strong style={{ fontSize: 11, color: 'var(--text-muted)' }}>SUGGESTIONS</strong>
            <ul style={{ paddingLeft: 16, marginTop: 6 }}>
              {data.suggestions.map((s, i) => (
                <li key={i} style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 4 }}>💡 {s}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    );
  }

  if (stage === 'qa') {
    const ut = data.unit_tests?.length || 0;
    const ft = data.functional_tests?.length || 0;
    const st = data.stress_tests?.length || 0;
    return (
      <div>
        <div style={{ display: 'flex', gap: 10, marginBottom: 12, flexWrap: 'wrap' }}>
          {[
            { label: 'Unit Tests', count: ut, color: '#3b82f6' },
            { label: 'Functional', count: ft, color: '#a78bfa' },
            { label: 'Stress', count: st, color: '#ef4444' },
            { label: 'Coverage', count: `${data.coverage_estimate || '?'}%`, color: '#22c55e' },
          ].map((m) => (
            <div key={m.label} style={{
              background: `${m.color}15`, padding: '8px 14px', borderRadius: 8, textAlign: 'center',
            }}>
              <div style={{ fontSize: 18, fontWeight: 700, color: m.color }}>{m.count}</div>
              <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>{m.label}</div>
            </div>
          ))}
        </div>
        {data.test_summary && (
          <p style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{data.test_summary}</p>
        )}
      </div>
    );
  }

  if (stage === 'deployment') {
    return (
      <div>
        {data.pr_url && (
          <div style={{ marginBottom: 10 }}>
            <strong style={{ fontSize: 11, color: 'var(--text-muted)' }}>PULL REQUEST</strong>
            <div style={{ fontSize: 12, color: 'var(--accent-blue)', marginTop: 4 }}>🔗 {data.pr_url}</div>
          </div>
        )}
        {data.environments && (
          <div style={{ marginBottom: 10 }}>
            <strong style={{ fontSize: 11, color: 'var(--text-muted)' }}>ENVIRONMENTS</strong>
            <div style={{ display: 'flex', gap: 6, marginTop: 4 }}>
              {data.environments.map((env) => (
                <span key={env} style={{
                  fontSize: 10, fontWeight: 600, padding: '3px 10px', borderRadius: 4,
                  background: 'rgba(34,197,94,0.1)', color: '#22c55e',
                }}>{env}</span>
              ))}
            </div>
          </div>
        )}
        {data.rollback_plan && (
          <div>
            <strong style={{ fontSize: 11, color: 'var(--text-muted)' }}>ROLLBACK PLAN</strong>
            <pre style={{
              fontSize: 10, color: 'var(--text-secondary)', marginTop: 4,
              background: 'var(--bg-primary)', padding: 8, borderRadius: 6,
              overflow: 'auto', border: '1px solid var(--border)',
            }}>{data.rollback_plan}</pre>
          </div>
        )}
      </div>
    );
  }

  return <pre>{JSON.stringify(data, null, 2)}</pre>;
}


/* ── Grooming Task Board ─────────────────────────────── */
function GroomingTaskBoard({ tasks, totalPoints, technicalNotes, groomingApproved, onApproveGrooming, onStartDev, hideActionButton, selectedTasks, onSelectionChange }) {
  const toggleTask = (idx) => {
    const next = new Set(selectedTasks);
    if (next.has(idx)) next.delete(idx);
    else next.add(idx);
    onSelectionChange(next);
  };

  const selectedPoints = tasks
    .filter((_, i) => selectedTasks.has(i))
    .reduce((sum, t) => sum + (t.points || 0), 0);

  return (
    <div style={{
      background: 'var(--bg-secondary)', border: '1px solid var(--border)',
      borderRadius: 'var(--radius)', padding: 20, marginBottom: 20,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
        <div>
          <h3 style={{ fontSize: 16, fontWeight: 700, marginBottom: 4 }}>🏗️ Groomed Tasks</h3>
          <p style={{ fontSize: 12, color: 'var(--text-muted)' }}>
            {groomingApproved
              ? 'Grooming approved! Click "Start Development" to begin coding.'
              : 'Review the tasks below, then approve grooming to proceed.'}
          </p>
        </div>
        <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
          <div style={{ textAlign: 'center', background: 'rgba(59,130,246,0.1)', padding: '6px 14px', borderRadius: 8 }}>
            <div style={{ fontSize: 18, fontWeight: 700, color: '#3b82f6' }}>{selectedPoints}</div>
            <div style={{ fontSize: 9, color: 'var(--text-muted)' }}>Points</div>
          </div>
          <div style={{ textAlign: 'center', background: 'rgba(34,197,94,0.1)', padding: '6px 14px', borderRadius: 8 }}>
            <div style={{ fontSize: 18, fontWeight: 700, color: '#22c55e' }}>{selectedTasks.size}</div>
            <div style={{ fontSize: 9, color: 'var(--text-muted)' }}>Tasks</div>
          </div>
        </div>
      </div>

      {technicalNotes && (
        <div style={{
          background: 'rgba(167,139,250,0.08)', border: '1px solid rgba(167,139,250,0.2)',
          borderRadius: 8, padding: '8px 12px', marginBottom: 14, fontSize: 12, color: 'var(--text-secondary)',
        }}>
          💡 {technicalNotes}
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 10, marginBottom: 16 }}>
        {tasks.map((task, i) => (
          <div
            key={i}
            onClick={() => toggleTask(i)}
            style={{
              background: selectedTasks.has(i) ? 'rgba(59,130,246,0.06)' : 'var(--bg-card)',
              border: `1px solid ${selectedTasks.has(i) ? 'var(--accent-blue)' : 'var(--border)'}`,
              borderRadius: 8, padding: 12, cursor: 'pointer', transition: 'all 0.2s',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
              <input
                type="checkbox"
                checked={selectedTasks.has(i)}
                onChange={() => toggleTask(i)}
                onClick={(e) => e.stopPropagation()}
                style={{ marginTop: 2, accentColor: 'var(--accent-blue)', cursor: 'pointer' }}
              />
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 3 }}>{task.title}</div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)', lineHeight: 1.4 }}>{task.description}</div>
                <div style={{ display: 'flex', gap: 8, marginTop: 6 }}>
                  <span style={{
                    fontSize: 10, fontWeight: 700, color: '#3b82f6',
                    background: 'rgba(59,130,246,0.1)', padding: '2px 8px', borderRadius: 4,
                  }}>{task.points} pts</span>
                  {task.assignee_role && (
                    <span style={{
                      fontSize: 10, color: 'var(--text-muted)',
                      background: 'var(--bg-elevated)', padding: '2px 8px', borderRadius: 4,
                    }}>{task.assignee_role}</span>
                  )}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Action buttons — hidden when parent provides consolidated bar */}
      {!hideActionButton && (
        !groomingApproved ? (
          <button
            className="btn btn-approve"
            onClick={onApproveGrooming}
            disabled={selectedTasks.size === 0}
            style={{ fontSize: 14, padding: '12px 28px', width: '100%' }}
          >
            ✓ Approve Grooming ({selectedTasks.size} task{selectedTasks.size !== 1 ? 's' : ''}, {selectedPoints} pts)
          </button>
        ) : (
          <button
            className="btn btn-primary"
            onClick={onStartDev}
            disabled={selectedTasks.size === 0}
            style={{
              background: 'linear-gradient(135deg, #3b82f6, #2563eb)',
              fontSize: 14, padding: '12px 28px', width: '100%',
            }}
          >
            💻 Start Development ({selectedTasks.size} task{selectedTasks.size !== 1 ? 's' : ''}, {selectedPoints} pts)
          </button>
        )
      )}
    </div>
  );
}

/* ── Code Review Results Panel ───────────────────────── */
function CodeReviewPanel({ data, onApprove }) {
  if (!data) return null;
  return (
    <div style={{
      background: 'var(--bg-secondary)', border: '1px solid var(--border)',
      borderRadius: 'var(--radius)', padding: 20, marginBottom: 20,
    }}>
      <h3 style={{ fontSize: 16, fontWeight: 700, marginBottom: 12 }}>🔍 Peer Review Results</h3>
      <OutputRenderer stage="code_review" data={data} />
      {onApprove && (
        <button
          className="btn btn-approve"
          onClick={onApprove}
          style={{ fontSize: 14, padding: '12px 28px', width: '100%', marginTop: 16 }}
        >
          ✓ Approve Code Changes
        </button>
      )}
    </div>
  );
}

/* ── QA Results Panel ────────────────────────────────── */
function QAResultsPanel({ data }) {
  if (!data) return null;

  // Support both real test results and simulated
  const results = data.results || [];
  const passed = data.passed || 0;
  const failed = data.failed || 0;
  const total = data.total || 0;
  const summary = data.test_summary || '';

  return (
    <div style={{
      background: 'var(--bg-secondary)', border: '1px solid var(--border)',
      borderRadius: 'var(--radius)', padding: 20, marginBottom: 20,
    }}>
      <h3 style={{ fontSize: 16, fontWeight: 700, marginBottom: 12 }}>🧪 End-to-End Test Results</h3>

      {/* Summary stats */}
      <div style={{ display: 'flex', gap: 12, marginBottom: 16 }}>
        <div style={{ background: 'rgba(34,197,94,0.1)', padding: '8px 16px', borderRadius: 8, textAlign: 'center' }}>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#22c55e' }}>{passed}</div>
          <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Passed</div>
        </div>
        <div style={{ background: failed > 0 ? 'rgba(239,68,68,0.1)' : 'rgba(148,163,184,0.1)', padding: '8px 16px', borderRadius: 8, textAlign: 'center' }}>
          <div style={{ fontSize: 22, fontWeight: 800, color: failed > 0 ? '#ef4444' : '#94a3b8' }}>{failed}</div>
          <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Failed</div>
        </div>
        <div style={{ background: 'rgba(59,130,246,0.1)', padding: '8px 16px', borderRadius: 8, textAlign: 'center' }}>
          <div style={{ fontSize: 22, fontWeight: 800, color: '#3b82f6' }}>{total}</div>
          <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Total</div>
        </div>
        {data.coverage_estimate != null && (
          <div style={{ background: 'rgba(167,139,250,0.1)', padding: '8px 16px', borderRadius: 8, textAlign: 'center' }}>
            <div style={{ fontSize: 22, fontWeight: 800, color: '#a78bfa' }}>{data.coverage_estimate}%</div>
            <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Pass Rate</div>
          </div>
        )}
      </div>

      {/* Individual test results */}
      {results.length > 0 && (
        <div style={{ marginBottom: 12 }}>
          {results.map((t, i) => (
            <div key={i} style={{
              display: 'flex', alignItems: 'center', gap: 10, padding: '8px 0',
              borderBottom: '1px solid var(--border)', fontSize: 13,
            }}>
              <span style={{
                fontSize: 11, fontWeight: 700, padding: '2px 8px', borderRadius: 4,
                background: t.status === 'PASS' ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)',
                color: t.status === 'PASS' ? '#22c55e' : '#ef4444',
              }}>
                {t.status === 'PASS' ? '✓' : '✗'} {t.status}
              </span>
              <span style={{ color: 'var(--text-primary)', fontWeight: 500 }}>{t.name}</span>
              <span style={{ color: 'var(--text-muted)', fontSize: 11, marginLeft: 'auto' }}>{t.detail}</span>
            </div>
          ))}
        </div>
      )}

      {/* Fallback to old format if no results array */}
      {results.length === 0 && <OutputRenderer stage="qa" data={data} />}

      {summary && <p style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 8 }}>{summary}</p>}
    </div>
  );
}

/* ── Deployment Success Panel ────────────────────────── */
function DeploymentSuccessPanel({ data, reqTitle }) {
  if (!data) return null;
  const cleanup = data.cleanup || {};
  const steps = cleanup.steps || [];
  return (
    <div style={{
      background: 'linear-gradient(135deg, rgba(34,197,94,0.08), rgba(22,163,74,0.04))',
      border: '1px solid rgba(34,197,94,0.3)',
      borderRadius: 'var(--radius)', padding: 24, marginBottom: 20, textAlign: 'center',
    }}>
      <div style={{ fontSize: 48, marginBottom: 12 }}>🔄</div>
      <h3 style={{ fontSize: 18, fontWeight: 700, color: '#22c55e', marginBottom: 8 }}>
        Cleanup Complete — Demo Reset
      </h3>
      <p style={{ fontSize: 13, color: 'var(--text-secondary)', marginBottom: 16 }}>
        "{reqTitle}" pipeline finished. Source code restored to original state, database cleared.
      </p>
      {steps.length > 0 && (
        <div style={{ textAlign: 'left', maxWidth: 400, margin: '0 auto' }}>
          {steps.map((s, i) => (
            <div key={i} style={{ display: 'flex', gap: 8, padding: '4px 0', fontSize: 12 }}>
              <span style={{ color: s.status === 'OK' ? '#22c55e' : s.status === 'SKIP' ? '#94a3b8' : '#ef4444' }}>
                {s.status === 'OK' ? '✓' : s.status === 'SKIP' ? '–' : '✗'}
              </span>
              <span style={{ color: 'var(--text-secondary)' }}>{s.name}</span>
              {s.detail && <span style={{ color: 'var(--text-muted)', marginLeft: 'auto' }}>{s.detail}</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/* ── Development Output Panel ────────────────────────── */
function DevelopmentPanel({ data }) {
  if (!data) return null;
  return (
    <div style={{
      background: 'var(--bg-secondary)', border: '1px solid var(--border)',
      borderRadius: 'var(--radius)', padding: 20, marginBottom: 20,
    }}>
      <h3 style={{ fontSize: 16, fontWeight: 700, marginBottom: 12 }}>💻 Code Changes</h3>
      <OutputRenderer stage="development" data={data} />
    </div>
  );
}


/* ── Flying Thumbs Up — animated emoji that flies across screen on stage completion ── */
function FlyingThumbsUp({ triggers }) {
  const [emojis, setEmojis] = useState([]);
  const prevTriggers = useRef(0);

  useEffect(() => {
    if (triggers > prevTriggers.current && triggers > 0) {
      const count = 6;
      const newEmojis = Array.from({ length: count }, (_, i) => ({
        id: Date.now() + i,
        left: 10 + Math.random() * 80,
        delay: Math.random() * 0.3,
        size: 28 + Math.random() * 24,
        drift: -30 + Math.random() * 60,
      }));
      setEmojis(prev => [...prev, ...newEmojis]);
      setTimeout(() => {
        setEmojis(prev => prev.filter(e => !newEmojis.find(n => n.id === e.id)));
      }, 2500);
    }
    prevTriggers.current = triggers;
  }, [triggers]);

  if (emojis.length === 0) return null;
  return (
    <div style={{ position: 'fixed', inset: 0, pointerEvents: 'none', zIndex: 9999, overflow: 'hidden' }}>
      {emojis.map(e => (
        <div key={e.id} style={{
          position: 'absolute', bottom: -60, left: `${e.left}%`,
          fontSize: e.size, animationDelay: `${e.delay}s`,
          animation: `flyUp 2s ease-out ${e.delay}s forwards`,
        }}>👍</div>
      ))}
      <style>{`@keyframes flyUp { 0%{transform:translateY(0) rotate(0deg);opacity:1} 60%{opacity:1} 100%{transform:translateY(-110vh) rotate(20deg);opacity:0} }`}</style>
    </div>
  );
}


/* ── Working Indicator — shows while Bedrock is processing ── */
function WorkingIndicator({ phase }) {
  const [msgIdx, setMsgIdx] = useState(0);

  const messages = {
    development: [
      "🧠 AI is analyzing the codebase structure...",
      "📝 Generating FastAPI route handlers...",
      "🔧 Writing SQLAlchemy models and queries...",
      "✨ Adding error handling and validation...",
      "📦 Packaging code changes for the Travel app...",
      "🔍 Reviewing generated code for consistency...",
    ],
    code_review: [
      "🔍 Scanning code for security vulnerabilities...",
      "📊 Analyzing code quality metrics...",
      "🧪 Checking test coverage requirements...",
      "📋 Reviewing naming conventions and structure...",
      "⚡ Evaluating performance implications...",
      "✅ Compiling review findings and suggestions...",
    ],
    qa: [
      "🧪 Connecting to Travel Destinations app...",
      "🌐 Running HTTP endpoint tests...",
      "📊 Checking API response formats...",
      "🔄 Testing data consistency...",
      "⚡ Measuring response times...",
      "📋 Compiling test results...",
    ],
    deployment: [
      "🔄 Restoring source files from backup...",
      "🗑️ Clearing database for fresh state...",
      "♻️ Resetting Travel Destinations app...",
    ],
  };

  const phaseMessages = messages[phase] || ["⏳ Processing..."];

  useEffect(() => {
    const interval = setInterval(() => {
      setMsgIdx((prev) => (prev + 1) % phaseMessages.length);
    }, 3000);
    return () => clearInterval(interval);
  }, [phaseMessages.length]);

  return (
    <div className="working-card">
      <div className="working-spinner" />
      <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text-primary)', marginBottom: 4 }}>
        {phaseMessages[msgIdx]}
        <span className="working-dots"><span /><span /><span /></span>
      </div>
      <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
        Powered by Amazon Bedrock · Claude Sonnet 4.5
      </div>
      <div className="working-shimmer" />
    </div>
  );
}


/* ── Board Card Component ────────────────────────────── */
function BoardCard({ req, isSelected, onToggle, onStart, onClick, selectable }) {
  const [expanded, setExpanded] = useState(false);
  const stageInfo = ALL_STAGES.find((s) => s.key === req.stage) || ALL_STAGES[0];
  const isRunning = req.stage !== 'requirements' && req.stage !== 'done';
  const descParts = (req.description || '').split('Acceptance Criteria:');
  const mainDesc = descParts[0].trim();
  const acText = descParts[1] || '';
  const acLines = acText.trim().split('\n').filter(l => l.trim());

  return (
    <div
      onClick={onClick}
      style={{
        background: isSelected ? 'rgba(245,158,11,0.06)' : 'var(--bg-card)',
        border: `1px solid ${isSelected ? 'var(--accent-orange)' : 'var(--border)'}`,
        borderRadius: 'var(--radius-sm)', padding: 14, marginBottom: 10,
        cursor: 'pointer', transition: 'all 0.2s',
      }}
      onMouseEnter={(e) => { if (!isSelected) e.currentTarget.style.borderColor = 'var(--border-light)'; }}
      onMouseLeave={(e) => { if (!isSelected) e.currentTarget.style.borderColor = 'var(--border)'; }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
        {selectable && (
          <input
            type="checkbox"
            checked={isSelected || false}
            onChange={(e) => { e.stopPropagation(); onToggle?.(); }}
            onClick={(e) => e.stopPropagation()}
            style={{ marginTop: 3, accentColor: 'var(--accent-orange)', cursor: 'pointer' }}
          />
        )}
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 4 }}>
            <span style={{ fontSize: 10, color: 'var(--text-muted)', fontFamily: 'monospace' }}>{req.id}</span>
            <button
              onClick={(e) => { e.stopPropagation(); setExpanded(!expanded); }}
              style={{
                background: 'none', border: 'none', cursor: 'pointer',
                fontSize: 11, color: 'var(--accent-blue)', padding: '2px 6px',
              }}
            >
              {expanded ? '▾ Hide' : '▸ View'}
            </button>
          </div>
          <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 4, lineHeight: 1.3 }}>{req.title}</div>

          {!expanded && (
            <div style={{ fontSize: 11, color: 'var(--text-muted)', lineHeight: 1.5 }}>
              {mainDesc.slice(0, 100)}{mainDesc.length > 100 ? '...' : ''}
            </div>
          )}

          {expanded && (
            <div style={{ marginTop: 4 }}>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.6, marginBottom: 8 }}>
                {mainDesc}
              </div>
              {acLines.length > 0 && (
                <div style={{
                  background: 'var(--bg-elevated)', borderRadius: 6, padding: 10,
                  border: '1px solid var(--border)',
                }}>
                  <div style={{ fontSize: 10, fontWeight: 700, color: 'var(--text-muted)', marginBottom: 6, textTransform: 'uppercase' }}>
                    Acceptance Criteria
                  </div>
                  {acLines.map((line, i) => (
                    <div key={i} style={{
                      fontSize: 11, color: 'var(--text-secondary)', lineHeight: 1.5,
                      padding: '3px 0', display: 'flex', gap: 6,
                    }}>
                      <span style={{ color: 'var(--accent-green)', flexShrink: 0 }}>✅</span>
                      <span>{line.replace(/^\d+\.\s*/, '')}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {!expanded && acLines.length > 0 && (
            <div style={{ fontSize: 10, color: 'var(--accent-green)', marginTop: 4 }}>
              ✅ {acLines.length} acceptance criteria
            </div>
          )}

          {isRunning && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 10, color: stageInfo.color, marginTop: 6 }}>
              <span style={{ animation: 'pulse 1.5s infinite' }}>●</span> {stageInfo.label}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/* ── Create Requirement Modal with AI Generate ──────── */
function CreateRequirementModal({ onClose, onCreate }) {
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [criteria, setCriteria] = useState([]);
  const [idea, setIdea] = useState('');
  const [generating, setGenerating] = useState(false);
  const [mode, setMode] = useState('ai');

  const handleGenerate = async () => {
    if (!idea.trim()) return;
    setGenerating(true);
    try {
      const result = await generateRequirement(idea);
      setTitle(result.title || '');
      setDescription(result.description || '');
      setCriteria(result.acceptance_criteria || []);
    } catch (e) {
      console.error('Generate failed:', e);
    }
    setGenerating(false);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    const desc = criteria.length > 0
      ? `${description}\n\nAcceptance Criteria:\n${criteria.map((c, i) => `${i + 1}. ${c}`).join('\n')}`
      : description;
    const fakeForm = new FormData();
    fakeForm.set('title', title);
    fakeForm.set('description', desc);
    onCreate({ preventDefault: () => {}, target: { reset: () => {} } }, fakeForm);
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ width: 580 }}>
        <h2>New Requirement</h2>
        <p className="modal-sub">
          Write your own or let AI generate a detailed requirement from a brief idea.
        </p>

        <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
          <button
            type="button"
            className={`btn btn-sm ${mode === 'ai' ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setMode('ai')}
          >
            ✨ Generate with AI
          </button>
          <button
            type="button"
            className={`btn btn-sm ${mode === 'manual' ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setMode('manual')}
          >
            ✏️ Write Manually
          </button>
        </div>

        {mode === 'ai' && (
          <div style={{ marginBottom: 16 }}>
            <div className="form-group">
              <label htmlFor="ai-idea">Describe your idea in a few words</label>
              <div style={{ display: 'flex', gap: 8 }}>
                <input
                  id="ai-idea"
                  value={idea}
                  onChange={(e) => setIdea(e.target.value)}
                  placeholder="e.g., user authentication, payment processing, search feature..."
                  autoFocus
                  style={{ flex: 1 }}
                  onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleGenerate(); } }}
                />
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={handleGenerate}
                  disabled={generating || !idea.trim()}
                  style={{ whiteSpace: 'nowrap' }}
                >
                  {generating ? '⏳ Generating...' : '✨ Generate'}
                </button>
              </div>
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="req-title">Title</label>
            <input
              id="req-title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Add user authentication"
              required
              autoFocus={mode === 'manual'}
            />
          </div>
          <div className="form-group">
            <label htmlFor="req-desc">Description</label>
            <textarea
              id="req-desc"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe the feature in plain language..."
              required
              style={{ minHeight: 80 }}
            />
          </div>

          {criteria.length > 0 && (
            <div className="form-group">
              <label>Acceptance Criteria (AI-generated, editable)</label>
              <div style={{
                background: 'var(--bg-primary)', border: '1px solid var(--border)',
                borderRadius: 'var(--radius-xs)', padding: 10,
              }}>
                {criteria.map((ac, i) => (
                  <div key={i} style={{
                    display: 'flex', alignItems: 'flex-start', gap: 8, marginBottom: 6,
                  }}>
                    <span style={{ color: 'var(--accent-green)', fontSize: 14, marginTop: 2 }}>✅</span>
                    <input
                      value={ac}
                      onChange={(e) => {
                        const updated = [...criteria];
                        updated[i] = e.target.value;
                        setCriteria(updated);
                      }}
                      style={{
                        flex: 1, background: 'transparent', border: 'none',
                        color: 'var(--text-secondary)', fontSize: 13, padding: '2px 0',
                        borderBottom: '1px solid var(--border)', outline: 'none',
                      }}
                    />
                    <button
                      type="button"
                      onClick={() => setCriteria(criteria.filter((_, j) => j !== i))}
                      style={{
                        background: 'none', border: 'none', color: 'var(--text-muted)',
                        cursor: 'pointer', fontSize: 14, padding: '2px 4px',
                      }}
                    >
                      ×
                    </button>
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => setCriteria([...criteria, ''])}
                  style={{
                    background: 'none', border: 'none', color: 'var(--accent-blue)',
                    cursor: 'pointer', fontSize: 12, marginTop: 4,
                  }}
                >
                  + Add criterion
                </button>
              </div>
            </div>
          )}

          <div className="modal-actions">
            <button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={!title.trim() || !description.trim()}>
              Create Requirement
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}


/* ── Main App ───────────────────────────────────────── */
export default function App() {
  const [requirements, setRequirements] = useState([]);
  const [events, setEvents] = useState([]);
  const [activeReq, setActiveReq] = useState(null);
  const [showCreate, setShowCreate] = useState(false);
  const [personas, setPersonas] = useState({});
  const [selected, setSelected] = useState(new Set());
  const [activeReqIds, setActiveReqIds] = useState([]);
  const [groomingApproved, setGroomingApproved] = useState(false);
  const [pipelineComplete, setPipelineComplete] = useState(false);
  const [taskSelections, setTaskSelections] = useState({}); // {reqId: Set of selected task indices}
  const [currentPhase, setCurrentPhase] = useState('grooming'); // tracks which phase the UI is showing
  const [streamingTasks, setStreamingTasks] = useState({}); // {reqId: [{task_title, files, summary}]}
  const [stageCompletions, setStageCompletions] = useState(0); // increments on each stage completion
  const feedEndRef = useRef(null);
  const seenEventIds = useRef(new Set());

  const refresh = useCallback(async () => {
    const data = await fetchRequirements();
    const list = Array.isArray(data) ? data : [];
    setRequirements(list);
    if (activeReq) {
      const updated = list.find((r) => r.id === activeReq.id);
      if (updated) setActiveReq(updated);
    }
  }, [activeReq]);

  useEffect(() => {
    refresh();
    fetchPersonas().then(setPersonas).catch(() => {});
    const ws = connectWebSocket((event) => {
      const key = `${event.requirement_id}:${event.stage}:${event.event_type}:${event.message}`;
      if (seenEventIds.current.has(key)) return;
      seenEventIds.current.add(key);
      if (seenEventIds.current.size > 500) {
        const arr = [...seenEventIds.current];
        seenEventIds.current = new Set(arr.slice(-300));
      }
      setEvents((prev) => [...prev, event].slice(-200));

      // Detect pipeline completion — show thumbs up then return to board
      if (event.stage === 'done' && event.event_type === 'completed') {
        setStageCompletions(prev => prev + 1);
        setPipelineComplete(true);
        setCurrentPhase('done');
        // Auto-return to board after 4 seconds
        setTimeout(() => {
          triggerCleanup().catch(() => {});
          setActiveReq(null);
          setActiveReqIds([]);
          setGroomingApproved(false);
          setPipelineComplete(false);
          setCurrentPhase('grooming');
          setStreamingTasks({});
          setEvents([]);
          fetchRequirements().then(setRequirements).catch(() => {});
        }, 4000);
      }

      // Handle streaming task code during development
      if (event.event_type === 'task_code' && event.data?.files) {
        setStageCompletions(prev => prev + 1);
        setStreamingTasks(prev => {
          const reqId = event.requirement_id;
          const existing = prev[reqId] || [];
          return {
            ...prev,
            [reqId]: [...existing, {
              task_title: event.data.task_title || `Task ${(event.data.task_index || 0) + 1}`,
              files: event.data.files,
              summary: event.data.summary || '',
              tasks_done: event.data.tasks_done || existing.length + 1,
              total_tasks: event.data.total_tasks || 1,
            }],
          };
        });
      }

      refresh();
    });
    return () => ws.close();
  }, []);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [events]);

  const handleCreate = async (e, formDataOverride) => {
    e.preventDefault();
    const form = formDataOverride || new FormData(e.target);
    await createRequirement({
      title: form.get('title'),
      description: form.get('description'),
    });
    setShowCreate(false);
    refresh();
  };

  const handleStart = async (req) => {
    setActiveReq(req);
    setActiveReqIds([req.id]);
    setGroomingApproved(false);
    setPipelineComplete(false);
    setCurrentPhase('grooming');
    setStreamingTasks({});
    setEvents([]);
    await startGrooming(req.id);
  };

  const handleStartSelected = async () => {
    if (selected.size === 0) return;
    const selectedIds = [...selected];
    const selectedReqs = selectedIds.map(id => requirements.find(r => r.id === id)).filter(Boolean);
    setSelected(new Set());
    // Set the first one as active for the pipeline view
    if (selectedReqs.length > 0) {
      setActiveReq(selectedReqs[0]);
      setActiveReqIds(selectedIds);
      setGroomingApproved(false);
      setPipelineComplete(false);
      setStreamingTasks({});
      setEvents([]);
    }
    // Groom all selected
    await groomBatch(selectedIds);
    setCurrentPhase('grooming');
  };

  const handleApproveGrooming = () => {
    setGroomingApproved(true);
    // Approve the grooming stage on the backend
    if (activeReq) {
      approveStage(activeReq.id, 'grooming', true);
    }
  };

  const handleStartDev = async (req) => {
    await startDevelopment(req.id);
  };

  const toggleSelect = (id) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleApprove = async (reqId, stage, approved) => {
    await approveStage(reqId, stage, approved);
    refresh();
  };

  const handleBackToBoard = () => {
    // Trigger cleanup to restore sample app to original state
    triggerCleanup().catch(() => {});
    setActiveReq(null);
    setActiveReqIds([]);
    setGroomingApproved(false);
    setPipelineComplete(false);
    setCurrentPhase('grooming');
    setStreamingTasks({});
    setStageCompletions(0);
    setEvents([]);
    refresh();
  };

  const activeEvents = activeReqIds.length > 0
    ? events.filter((e) => activeReqIds.includes(e.requirement_id))
    : activeReq
      ? events.filter((e) => e.requirement_id === activeReq.id)
      : events;

  const pendingApproval = activeEvents.find(
    (e) => e.event_type === 'approval_needed' &&
      !activeEvents.some(
        (a) => (a.event_type === 'approved' || a.event_type === 'rejected' || a.event_type === 'completed') &&
          a.stage === e.stage && a.timestamp > e.timestamp
      )
  );

  const readyReqs = requirements.filter((r) => r.stage === 'requirements');

  // Determine what stage outputs are available (check across all active reqs)
  const aiOutput = activeReq?.ai_output || {};
  const allActiveOutputs = activeReqIds
    .map(id => requirements.find(r => r.id === id))
    .filter(Boolean);
  const hasGroomingOutput = allActiveOutputs.some(r => r.ai_output?.grooming?.tasks);
  const hasDevelopmentOutput = allActiveOutputs.some(r => r.ai_output?.development);
  const hasCodeReviewOutput = allActiveOutputs.some(r => r.ai_output?.code_review);
  const hasQAOutput = allActiveOutputs.some(r => r.ai_output?.qa);
  const hasDeploymentOutput = allActiveOutputs.some(r => r.ai_output?.deployment);

  // Compute stage counts for the pipeline tracker
  const totalReqs = activeReqIds.length || 1;
  const stageCounts = {
    grooming: { done: allActiveOutputs.filter(r => r.ai_output?.grooming).length, total: totalReqs },
    development: { done: allActiveOutputs.filter(r => r.ai_output?.development).length, total: totalReqs },
    code_review: { done: allActiveOutputs.filter(r => r.ai_output?.code_review).length, total: totalReqs },
    qa: { done: allActiveOutputs.filter(r => r.ai_output?.qa).length, total: totalReqs },
    deployment: { done: allActiveOutputs.filter(r => r.ai_output?.deployment).length, total: totalReqs },
  };

  // Find any pending approval across all active requirements
  const anyPendingStage = (() => {
    for (const evt of [...activeEvents].reverse()) {
      if (evt.event_type === 'approval_needed') {
        const laterResolved = activeEvents.some(
          a => (a.event_type === 'approved' || a.event_type === 'rejected' || a.event_type === 'completed') &&
            a.stage === evt.stage && a.timestamp > evt.timestamp
        );
        if (!laterResolved) return evt.stage;
      }
    }
    return null;
  })();

  // Helper to approve all active reqs for a stage
  const approveAllForStage = (stage) => {
    activeReqIds.forEach(id => approveStage(id, stage, true));
    refresh();
  };

  return (
    <div>
      <FlyingThumbsUp triggers={stageCompletions} />
      {/* Header */}
      <header className="app-header">
        <div className="logo-area">
          <div className="logo-icon">⚡</div>
          <div className="logo-text">
            <h1>AI-DLC</h1>
            <span className="subtitle">AI-Driven Development Lifecycle</span>
          </div>
        </div>
        <div className="header-actions">
          <span style={{ fontSize: 11, color: 'var(--text-muted)', marginRight: 4 }}>
            {personas.requirements?.mode === 'cloud' ? '☁️ AgentCore' : personas.requirements?.mode || ''}
          </span>
          <div className="connection-dot" title={personas.requirements?.status === 'deployed' ? 'Agents deployed' : 'Connected'} />
          {!activeReq && (
            <button className="btn btn-primary" onClick={() => setShowCreate(true)}>
              + New Requirement
            </button>
          )}
        </div>
      </header>

      {/* Pipeline tracker for active requirement */}
      {activeReq && (
        <div style={{ padding: '0 24px' }}>
          <PipelineTracker currentStage={currentPhase} personas={personas} stageCounts={stageCounts} />
        </div>
      )}

      {/* Main layout */}
      <div className="app-layout no-sidebar">
        <div className="main-area">
          {/* ── Backlog Board ── */}
          {!activeReq && (
            <div>
              <div style={{
                display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                marginBottom: 16, paddingBottom: 12, borderBottom: '1px solid var(--border)',
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <span style={{ fontSize: 20 }}>📋</span>
                  <h2 style={{ fontSize: 18, fontWeight: 700 }}>Requirements Backlog</h2>
                  <span style={{
                    fontSize: 12, background: 'var(--bg-elevated)', color: 'var(--text-muted)',
                    padding: '3px 10px', borderRadius: 10, fontWeight: 600,
                  }}>{readyReqs.length} items</span>
                </div>
                <button
                  onClick={async () => { await resetBoard(); refresh(); }}
                  style={{
                    padding: '8px 18px', border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-xs)', background: 'none', cursor: 'pointer',
                    fontSize: 13, color: 'var(--text-muted)', fontFamily: 'inherit',
                    transition: 'all 0.2s',
                  }}
                  onMouseEnter={(e) => { e.currentTarget.style.borderColor = 'var(--accent-green)'; e.currentTarget.style.color = 'var(--accent-green)'; }}
                  onMouseLeave={(e) => { e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.color = 'var(--text-muted)'; }}
                >
                  🔄 Reset Board
                </button>
              </div>

              {/* Selection action bar */}
              {selected.size > 0 && (
                <div style={{
                  background: 'linear-gradient(135deg, rgba(245,158,11,0.1), rgba(249,115,22,0.05))',
                  border: '1px solid rgba(245,158,11,0.3)',
                  borderRadius: 'var(--radius-sm)', padding: '12px 20px', marginBottom: 16,
                  display: 'flex', alignItems: 'center', gap: 14,
                }}>
                  <span style={{ fontSize: 14, fontWeight: 700, color: 'var(--accent-orange)' }}>
                    {selected.size} selected
                  </span>
                  <button className="btn btn-primary" onClick={handleStartSelected}
                    style={{ background: 'linear-gradient(135deg, #f59e0b, #f97316)', fontSize: 14, padding: '10px 24px' }}>
                    🚀 Start Grooming
                  </button>
                  <button className="btn btn-ghost btn-sm" onClick={() => setSelected(new Set())}>
                    Clear
                  </button>
                </div>
              )}

              {/* Card grid */}
              <div style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fill, minmax(320px, 1fr))',
                gap: 12,
              }}>
                {readyReqs.map((req) => (
                  <BoardCard
                    key={req.id} req={req}
                    isSelected={selected.has(req.id)}
                    onToggle={() => toggleSelect(req.id)}
                    onStart={() => handleStart(req)}
                    onClick={() => toggleSelect(req.id)}
                    selectable
                  />
                ))}
              </div>

              {readyReqs.length === 0 && (
                <div style={{
                  textAlign: 'center', padding: '60px 20px', color: 'var(--text-muted)',
                }}>
                  <div style={{ fontSize: 48, marginBottom: 12, opacity: 0.4 }}>📋</div>
                  <p style={{ fontSize: 14 }}>No requirements in backlog. Add one to get started!</p>
                </div>
              )}
            </div>
          )}

          {/* ── Active Requirement Pipeline View ── */}
          {activeReq && (
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16 }}>
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={handleBackToBoard}
                  style={{ border: '1px solid var(--border)', color: 'var(--text-primary)' }}
                >
                  ← Back to Board
                </button>
                <h2 style={{ fontSize: 16, fontWeight: 600 }}>
                  {hasGroomingOutput && !groomingApproved ? '🏗️ Tasks' :
                   hasDevelopmentOutput && !hasCodeReviewOutput ? '💻 Development' :
                   hasCodeReviewOutput && !hasQAOutput ? '🔍 Peer Review' :
                   hasQAOutput && !hasDeploymentOutput ? '🧪 Testing' :
                   hasDeploymentOutput ? '🔄 CleanUp' :
                   activeReq.title}
                </h2>
                <span className={`stage-badge ${activeReq.stage}`} style={{ fontSize: 10 }}>
                  {(ALL_STAGES.find(s => s.key === activeReq.stage) || {}).label || activeReq.stage}
                </span>
              </div>

              {/* Stage progress indicator — shows which stage is active and how many reqs processed */}
              {groomingApproved && !pipelineComplete && (() => {
                const phase = currentPhase;
                const stageInfo = STAGES.find(s => s.key === phase);
                const count = stageCounts[phase];
                if (!stageInfo || !count) return null;
                const pct = count.total > 0 ? Math.round((count.done / count.total) * 100) : 0;
                return (
                  <div style={{
                    background: 'var(--bg-secondary)', border: '1px solid var(--border)',
                    borderRadius: 'var(--radius-sm)', padding: '10px 16px', marginBottom: 16,
                    display: 'flex', alignItems: 'center', gap: 14,
                  }}>
                    <span style={{ fontSize: 24 }}>{stageInfo.icon}</span>
                    <div style={{ flex: 1 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                        <span style={{ fontSize: 13, fontWeight: 600 }}>{stageInfo.label}</span>
                        <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                          {count.done}/{count.total} {count.done < count.total ? '— AI is processing...' : '✓ Complete'}
                        </span>
                      </div>
                      <div style={{ background: 'var(--bg-elevated)', borderRadius: 4, height: 6, overflow: 'hidden' }}>
                        <div style={{
                          background: `linear-gradient(90deg, ${stageInfo.color}, ${stageInfo.color}cc)`,
                          height: '100%', width: `${pct}%`, transition: 'width 0.5s ease', borderRadius: 4,
                        }} />
                      </div>
                    </div>
                  </div>
                );
              })()}

              {/* Cleanup working indicator */}
              {currentPhase === 'deployment' && !pipelineComplete && (
                <WorkingIndicator phase="deployment" />
              )}

              {/* Pipeline completion — animated thumbs up, auto-returns to board */}
              {pipelineComplete && (
                <div style={{
                  background: 'linear-gradient(135deg, rgba(34,197,94,0.08), rgba(22,163,74,0.04))',
                  border: '1px solid rgba(34,197,94,0.3)',
                  borderRadius: 'var(--radius)', padding: 32, marginBottom: 20, textAlign: 'center',
                }}>
                  <div style={{ fontSize: 64, marginBottom: 12, animation: 'thumbsBounce 0.6s ease' }}>👍</div>
                  <h3 style={{ fontSize: 20, fontWeight: 700, color: '#22c55e', marginBottom: 8 }}>
                    Pipeline Complete!
                  </h3>
                  <p style={{ fontSize: 14, color: 'var(--text-secondary)', marginBottom: 8 }}>
                    All stages finished successfully. Returning to board...
                  </p>
                  <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                    Cleaning up and restoring sample app to original state
                  </div>
                  <style>{`@keyframes thumbsBounce { 0%{transform:scale(0.3) rotate(-20deg);opacity:0} 50%{transform:scale(1.2) rotate(10deg);opacity:1} 100%{transform:scale(1) rotate(0deg);opacity:1} }`}</style>
                </div>
              )}

              {/* Grooming Task Board — hide once approved */}
              {!pipelineComplete && !groomingApproved && (() => {
                const groomedReqs = activeReqIds
                  .map(id => requirements.find(r => r.id === id))
                  .filter(r => r?.ai_output?.grooming?.tasks);
                if (groomedReqs.length === 0) return null;

                // Aggregate totals across all requirements using actual selections
                const allTasks = groomedReqs.flatMap(r => {
                  const sel = taskSelections[r.id] || new Set(r.ai_output.grooming.tasks.map((_, i) => i));
                  return r.ai_output.grooming.tasks
                    .filter((_, i) => sel.has(i))
                    .map(t => ({ ...t, reqId: r.id }));
                });
                const totalPoints = allTasks.reduce((sum, t) => sum + (t.points || 0), 0);

                return (
                  <div style={{ marginBottom: 20 }}>
                    {/* Per-requirement task boards */}
                    {groomedReqs.map(req => (
                      <div key={req.id} style={{ marginBottom: 16 }}>
                        <div style={{
                          fontSize: 13, fontWeight: 700, color: 'var(--accent-orange)',
                          marginBottom: 8, padding: '6px 0',
                          borderBottom: '1px solid var(--border)',
                          display: 'flex', alignItems: 'center', gap: 8,
                        }}>
                          <span>📋</span> {req.title}
                          <span style={{
                            fontSize: 10, background: 'rgba(245,158,11,0.15)',
                            color: 'var(--accent-orange)', padding: '2px 8px', borderRadius: 4,
                          }}>
                            {req.ai_output.grooming.tasks.length} tasks · {req.ai_output.grooming.total_points} pts
                          </span>
                        </div>
                        <GroomingTaskBoard
                          tasks={req.ai_output.grooming.tasks}
                          totalPoints={req.ai_output.grooming.total_points}
                          technicalNotes={req.ai_output.grooming.technical_notes}
                          hideActionButton
                          selectedTasks={taskSelections[req.id] || new Set(req.ai_output.grooming.tasks.map((_, i) => i))}
                          onSelectionChange={(sel) => {
                            setTaskSelections(prev => ({ ...prev, [req.id]: sel }));
                          }}
                        />
                      </div>
                    ))}

                    {/* Single consolidated action bar */}
                    <div style={{
                      background: 'linear-gradient(135deg, rgba(59,130,246,0.1), rgba(37,99,235,0.05))',
                      border: '1px solid rgba(59,130,246,0.3)',
                      borderRadius: 'var(--radius)', padding: '16px 20px',
                      display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16,
                    }}>
                      <div style={{ display: 'flex', gap: 20, alignItems: 'center' }}>
                        <div>
                          <div style={{ fontSize: 22, fontWeight: 800, color: '#3b82f6' }}>{allTasks.length}</div>
                          <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Total Tasks</div>
                        </div>
                        <div>
                          <div style={{ fontSize: 22, fontWeight: 800, color: '#a78bfa' }}>{totalPoints}</div>
                          <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Story Points</div>
                        </div>
                        <div>
                          <div style={{ fontSize: 22, fontWeight: 800, color: '#22c55e' }}>{groomedReqs.length}</div>
                          <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>Requirements</div>
                        </div>
                      </div>
                      <button
                        className="btn btn-primary"
                        onClick={() => {
                          setGroomingApproved(true);
                          setCurrentPhase('development');
                          groomedReqs.forEach(r => {
                            approveStage(r.id, 'grooming', true);
                            startDevelopment(r.id);
                          });
                        }}
                        style={{
                          background: 'linear-gradient(135deg, #3b82f6, #2563eb)',
                          fontSize: 15, padding: '12px 32px', whiteSpace: 'nowrap',
                        }}
                      >
                        ✓ Approve &amp; Start Development
                      </button>
                    </div>
                  </div>
                );
              })()}

              {/* Development — hide once code review starts */}
              {groomingApproved && !pipelineComplete && !hasCodeReviewOutput && (
                <div>
                  {/* Task-by-task streaming display */}
                  {(() => {
                    const totalReqs = activeReqIds.length;
                    const doneReqs = allActiveOutputs.filter(r => r.ai_output?.development).length;
                    const allDone = doneReqs >= totalReqs && totalReqs > 0;

                    // Collect streaming tasks across all active requirements
                    const hasStreamingTasks = activeReqIds.some(id => (streamingTasks[id] || []).length > 0);

                    return (
                      <>
                        {/* Show working indicator only if nothing streamed yet and not all done */}
                        {!allDone && !hasStreamingTasks && (
                          <WorkingIndicator phase="development" />
                        )}

                        {/* Show streaming task code as it arrives */}
                        {activeReqIds.map(reqId => {
                          const req = requirements.find(r => r.id === reqId);
                          const tasks = streamingTasks[reqId] || [];
                          const finalOutput = req?.ai_output?.development;
                          if (tasks.length === 0 && !finalOutput) return null;

                          const lastTask = tasks[tasks.length - 1];
                          const tasksDone = lastTask?.tasks_done || tasks.length;
                          const totalTasks = lastTask?.total_tasks || 1;
                          const isReqDone = !!finalOutput;
                          const pct = isReqDone ? 100 : Math.round((tasksDone / totalTasks) * 100);

                          return (
                            <div key={reqId} style={{ marginBottom: 20 }}>
                              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
                                <span style={{ fontSize: 14, fontWeight: 700, color: 'var(--accent-blue)' }}>
                                  💻 {req?.title || reqId}
                                </span>
                                <span style={{
                                  fontSize: 11, color: 'var(--text-muted)',
                                  background: 'var(--bg-elevated)', padding: '2px 8px', borderRadius: 4,
                                }}>
                                  {isReqDone ? '✅ Complete' : `${tasksDone}/${totalTasks} tasks`}
                                </span>
                              </div>

                              {/* Task progress bar */}
                              {!isReqDone && (
                                <div style={{
                                  background: 'var(--bg-elevated)', borderRadius: 6, height: 6,
                                  marginBottom: 12, overflow: 'hidden',
                                }}>
                                  <div style={{
                                    background: 'linear-gradient(90deg, #3b82f6, #2563eb)',
                                    height: '100%', width: `${pct}%`,
                                    transition: 'width 0.5s ease',
                                    borderRadius: 6,
                                  }} />
                                </div>
                              )}

                              {/* Show each task's code as it streams in */}
                              {tasks.map((task, ti) => (
                                <div key={ti} style={{
                                  background: 'var(--bg-secondary)', border: '1px solid var(--border)',
                                  borderRadius: 'var(--radius)', padding: 14, marginBottom: 10,
                                }}>
                                  {task.summary && (
                                    <p style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 8 }}>{task.summary}</p>
                                  )}
                                  {task.files.map((f, fi) => (
                                    <div key={fi} style={{ marginBottom: 6 }}>
                                      <div style={{
                                        fontSize: 11, fontWeight: 600, color: '#3b82f6',
                                        background: 'rgba(59,130,246,0.1)', padding: '4px 8px',
                                        borderRadius: '6px 6px 0 0', fontFamily: 'monospace',
                                      }}>
                                        📄 {f.path} <span style={{ color: 'var(--text-muted)' }}>({f.language})</span>
                                      </div>
                                      <pre style={{
                                        background: '#0d1117', padding: 10, borderRadius: '0 0 6px 6px',
                                        fontSize: 11, overflow: 'auto', maxHeight: 200,
                                        border: '1px solid var(--border)', color: '#e6edf3',
                                      }}>
                                        {f.content}
                                      </pre>
                                    </div>
                                  ))}
                                </div>
                              ))}

                              {/* Show working indicator for this req if still generating */}
                              {!isReqDone && tasks.length > 0 && tasksDone < totalTasks && (
                                <WorkingIndicator phase="development" />
                              )}
                            </div>
                          );
                        })}

                        {/* Proceed button — only when ALL code is generated */}
                        {allDone && anyPendingStage === 'development' && (
                          <button
                            className="btn btn-primary"
                            onClick={() => { setCurrentPhase('code_review'); approveAllForStage('development'); }}
                            style={{ width: '100%', fontSize: 14, padding: '12px 28px', marginBottom: 16,
                                     background: 'linear-gradient(135deg, #a78bfa, #7c3aed)' }}
                          >
                            🔍 Proceed to Peer Review
                          </button>
                        )}
                      </>
                    );
                  })()}
                </div>
              )}

              {/* Code Review — waiting indicator + results */}
              {currentPhase === 'code_review' && !hasCodeReviewOutput && !pipelineComplete && (
                <WorkingIndicator phase="code_review" />
              )}
              {hasCodeReviewOutput && !pipelineComplete && !hasQAOutput && (
                <div>
                  {allActiveOutputs.filter(r => r.ai_output?.code_review).map(r => (
                    <div key={r.id}>
                      <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--accent-purple)', marginBottom: 8 }}>
                        🔍 {r.title}
                      </div>
                      <CodeReviewPanel data={r.ai_output.code_review} />
                    </div>
                  ))}
                  {anyPendingStage === 'code_review' && (
                    <button
                      className="btn btn-approve"
                      onClick={() => { setCurrentPhase('qa'); approveAllForStage('code_review'); }}
                      style={{ width: '100%', fontSize: 14, padding: '12px 28px', marginBottom: 16 }}
                    >
                      ✓ Approve Code Changes — Proceed to Testing
                    </button>
                  )}
                </div>
              )}

              {/* QA — waiting indicator + results */}
              {currentPhase === 'qa' && !hasQAOutput && !pipelineComplete && (
                <WorkingIndicator phase="qa" />
              )}
              {hasQAOutput && !pipelineComplete && !hasDeploymentOutput && (
                <div>
                  {allActiveOutputs.filter(r => r.ai_output?.qa).map(r => (
                    <div key={r.id}>
                      <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--accent-green)', marginBottom: 8 }}>
                        🧪 {r.title}
                      </div>
                      <QAResultsPanel data={r.ai_output.qa} />
                    </div>
                  ))}
                  {anyPendingStage === 'qa' && (
                    <div>
                      <a
                        href="http://localhost:8080"
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn btn-primary"
                        style={{ width: '100%', fontSize: 14, padding: '12px 28px', marginBottom: 10,
                                 background: 'linear-gradient(135deg, #0f766e, #059669)', display: 'block',
                                 textAlign: 'center', textDecoration: 'none', color: '#fff', borderRadius: 'var(--radius-sm)' }}
                      >
                        🌐 View Changes on Travel Destinations App
                      </a>
                      <button
                        className="btn btn-primary"
                        onClick={() => { setCurrentPhase('deployment'); approveAllForStage('qa'); }}
                        style={{ width: '100%', fontSize: 14, padding: '12px 28px', marginBottom: 16,
                                 background: 'linear-gradient(135deg, #ef4444, #dc2626)' }}
                      >
                        🔄 Proceed to CleanUp
                      </button>
                    </div>
                  )}
                </div>
              )}

              {/* Agent chat feed — only show when no task board is visible */}
              {(() => {
                const groomedReqs = activeReqIds
                  .map(id => requirements.find(r => r.id === id))
                  .filter(r => r?.ai_output?.grooming?.tasks);
                const showFeed = groomedReqs.length === 0 || pipelineComplete;
                if (!showFeed) return null;
                return (
              <div className="agent-feed">
                {activeEvents.length === 0 ? (
                  <div className="feed-empty">
                    <div className="empty-icon">🤖</div>
                    <h3>Agents are standing by</h3>
                    <p>The AI team will process this requirement through the pipeline.</p>
                  </div>
                ) : (
                  <>
                    {activeEvents.map((event, i) => (
                      <React.Fragment key={i}>
                        <ChatMessage event={event} />
                        {/* Show approval gate for stages that aren't handled by dedicated panels */}
                        {/* Approval gates are handled by dedicated stage buttons — hide from chat feed */}
                        {false && event.event_type === 'approval_needed' &&
                          pendingApproval?.stage === event.stage &&
                          event.stage !== 'grooming' &&
                          event.stage !== 'development' &&
                          event.stage !== 'code_review' &&
                          event.stage !== 'qa' && (
                          <div className="approval-gate">
                            <h4>🛑 Human Approval Required</h4>
                            <p>
                              <strong>{event.agent_name || 'The AI agent'}</strong> has completed the{' '}
                              <strong>{(ALL_STAGES.find(s => s.key === event.stage) || {}).label || event.stage}</strong> phase.
                              Review the output above, then approve to continue.
                            </p>
                            <div className="approval-buttons">
                              <button className="btn btn-approve btn-sm" onClick={() => handleApprove(activeReq.id, event.stage, true)}>
                                ✓ Approve &amp; Continue
                              </button>
                              <button className="btn btn-reject btn-sm" onClick={() => handleApprove(activeReq.id, event.stage, false)}>
                                ✗ Reject
                              </button>
                            </div>
                          </div>
                        )}
                      </React.Fragment>
                    ))}

                    {/* Typing indicator when pipeline is running */}
                    {activeReq.stage !== 'done' && activeReq.stage !== 'grooming' && !pendingApproval && activeEvents.length > 0 && !pipelineComplete && (
                      <div className="chat-message">
                        <div className="chat-avatar">🤖</div>
                        <div className="chat-body">
                          <div className="typing-indicator">
                            <span /><span /><span />
                          </div>
                        </div>
                      </div>
                    )}
                    <div ref={feedEndRef} />
                  </>
                )}
              </div>
                );
              })()}
            </div>
          )}
        </div>
      </div>

      {/* Create modal */}
      {showCreate && (
        <CreateRequirementModal
          onClose={() => setShowCreate(false)}
          onCreate={handleCreate}
        />
      )}
    </div>
  );
}
