import React, { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, ChevronLeft, ChevronRight, Clock, Cloud, Send } from "lucide-react";
import api, { getApiErrorMessage } from "../../api/client";
import { Alert, Badge, Modal, Spinner } from "../../components/common/UI";

function formatClock(totalSeconds) {
  const s = Math.max(0, Math.floor(totalSeconds));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export default function StudentExamScreen() {
  const { id } = useParams();
  const location = useLocation();
  const navigate = useNavigate();

  const [attempt, setAttempt] = useState(location.state?.initialData || null);
  const [answers, setAnswers] = useState(location.state?.initialData?.saved_answers || {});
  const [currentIdx, setCurrentIdx] = useState(0);
  const [remaining, setRemaining] = useState(null);
  const [loading, setLoading] = useState(!location.state?.initialData);
  const [saveState, setSaveState] = useState("idle"); // idle | saving | saved | error
  const [submitting, setSubmitting] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [error, setError] = useState("");

  const expiresMsRef = useRef(null);
  const clockOffsetRef = useRef(0);
  const autoSubmittedRef = useRef(false);
  const answersRef = useRef(answers);
  answersRef.current = answers;

  const hydrateAttempt = useCallback(
    (data) => {
      if (data.expired_or_submitted) {
        navigate(`/student/results/${data.attempt_id}`, { replace: true });
        return;
      }
      setAttempt(data);
      setAnswers(data.saved_answers || {});
      const serverMs = new Date(data.server_time).getTime();
      const expiresMs = new Date(data.expires_at).getTime();
      clockOffsetRef.current = serverMs - Date.now();
      expiresMsRef.current = expiresMs;
      const secs = Math.max(0, Math.ceil((expiresMs - (Date.now() + clockOffsetRef.current)) / 1000));
      setRemaining(secs);
    },
    [navigate]
  );

  // Always re-sync with backend on mount / page refresh to guarantee persistent timer
  useEffect(() => {
    setLoading(true);
    api
      .get(`/student/attempts/${id}/`)
      .then((res) => hydrateAttempt(res.data))
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [id, hydrateAttempt]);

  const submitAttempt = useCallback(
    async (isAuto = false) => {
      if (submitting || autoSubmittedRef.current) return;
      autoSubmittedRef.current = true;
      setSubmitting(true);
      setConfirmOpen(false);
      setError("");
      try {
        await api.post(`/student/attempts/${id}/submit/`, { answers: answersRef.current });
        navigate(`/student/results/${id}`, {
          replace: true,
          state: { autoSubmitted: isAuto },
        });
      } catch (err) {
        if (err?.response?.status === 409) {
          navigate(`/student/results/${id}`, { replace: true });
          return;
        }
        autoSubmittedRef.current = false;
        setError(getApiErrorMessage(err, "Failed to submit assessment."));
        setSubmitting(false);
      }
    },
    [id, navigate, submitting]
  );

  // Live countdown ticker anchored strictly to server UTC expires_at
  useEffect(() => {
    if (!expiresMsRef.current) return;
    const interval = setInterval(() => {
      const syncedNow = Date.now() + clockOffsetRef.current;
      const secs = Math.max(0, Math.ceil((expiresMsRef.current - syncedNow) / 1000));
      setRemaining(secs);
      if (secs <= 0 && !autoSubmittedRef.current) {
        clearInterval(interval);
        submitAttempt(true);
      }
    }, 500);
    return () => clearInterval(interval);
  }, [attempt, submitAttempt]);

  const selectOption = async (questionId, optionKey) => {
    const next = { ...answers, [questionId]: optionKey };
    setAnswers(next);
    setSaveState("saving");
    try {
      await api.patch(`/student/attempts/${id}/answers/`, {
        question_id: questionId,
        selected_option: optionKey,
      });
      setSaveState("saved");
    } catch (err) {
      if (err?.response?.status === 409) {
        navigate(`/student/results/${id}`, { replace: true });
        return;
      }
      setSaveState("error");
    }
  };

  if (loading) return <Spinner label="Syncing assessment session & timer..." />;
  if (error && !attempt) return <Alert type="error" message={error} />;
  if (!attempt) return null;

  const questions = attempt.questions || [];
  const currentQ = questions[currentIdx];
  const answeredCount = questions.filter((q) => answers[q.id]).length;
  const urgent = remaining !== null && remaining <= 120;

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Sticky Exam Top Bar */}
      <header className="sticky top-0 z-30 bg-white border-b border-slate-200 px-4 sm:px-8 h-16 flex items-center justify-between gap-4 shadow-sm">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <Badge status="STUDENT">{attempt.course_code}</Badge>
            <h1 className="text-sm sm:text-base font-bold text-slate-900 truncate">{attempt.assessment_title}</h1>
          </div>
          <p className="text-xs text-slate-500 hidden sm:flex items-center gap-1.5 mt-0.5">
            <Cloud className="w-3.5 h-3.5" />
            {saveState === "saving"
              ? "Saving answer..."
              : saveState === "saved"
              ? "All changes saved to server"
              : saveState === "error"
              ? "Sync warning — will send on submit"
              : "Answers autosave automatically"}
          </p>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <div
            className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl font-mono text-sm sm:text-base font-bold border ${
              urgent
                ? "bg-rose-50 text-rose-700 border-rose-300 animate-pulse"
                : "bg-slate-900 text-white border-slate-900"
            }`}
          >
            <Clock className="w-4 h-4" />
            {remaining !== null ? formatClock(remaining) : "--:--"}
          </div>
          <button
            onClick={() => setConfirmOpen(true)}
            disabled={submitting}
            className="btn-success text-xs sm:text-sm"
          >
            <Send className="w-4 h-4" /> Submit
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto p-4 sm:p-6 grid grid-cols-1 lg:grid-cols-4 gap-6">
        {error && (
          <div className="lg:col-span-4">
            <Alert type="error" message={error} onClose={() => setError("")} />
          </div>
        )}

        {/* Active Question */}
        <section className="lg:col-span-3 card p-6 flex flex-col justify-between gap-6">
          {currentQ && (
            <div className="space-y-5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-brand-600">
                    Question {currentIdx + 1} of {questions.length}
                  </span>
                  <Badge status="DRAFT">{currentQ.topic_name}</Badge>
                </div>
                <span className="text-xs font-semibold text-slate-500">{currentQ.marks} mark(s)</span>
              </div>

              <h2 className="text-lg font-semibold text-slate-900 leading-relaxed">
                {currentQ.question_text}
              </h2>

              <div className="space-y-3 pt-1">
                {["A", "B", "C", "D"].map((letter) => {
                  const text = currentQ[`option_${letter.toLowerCase()}`];
                  const selected = answers[currentQ.id] === letter;
                  return (
                    <button
                      key={letter}
                      type="button"
                      onClick={() => selectOption(currentQ.id, letter)}
                      className={`w-full text-left rounded-xl border-2 p-4 flex items-center gap-3.5 transition ${
                        selected
                          ? "border-brand-600 bg-brand-50/70 text-brand-950 shadow-sm"
                          : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50 text-slate-800"
                      }`}
                    >
                      <span
                        className={`w-8 h-8 rounded-lg text-sm font-bold flex items-center justify-center shrink-0 ${
                          selected ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {letter}
                      </span>
                      <span className="text-sm font-medium">{text}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          <div className="pt-5 border-t border-slate-100 flex items-center justify-between">
            <button
              onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
              disabled={currentIdx === 0}
              className="btn-secondary"
            >
              <ChevronLeft className="w-4 h-4" /> Previous
            </button>
            {currentIdx < questions.length - 1 ? (
              <button
                onClick={() => setCurrentIdx((i) => Math.min(questions.length - 1, i + 1))}
                className="btn-primary"
              >
                Next <ChevronRight className="w-4 h-4" />
              </button>
            ) : (
              <button onClick={() => setConfirmOpen(true)} className="btn-success">
                <CheckCircle2 className="w-4 h-4" /> Review & Submit
              </button>
            )}
          </div>
        </section>

        {/* Question Palette Sidebar */}
        <aside className="card p-5 h-fit space-y-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900">Question Palette</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              {answeredCount} of {questions.length} answered
            </p>
          </div>
          <div className="grid grid-cols-5 gap-2">
            {questions.map((q, idx) => {
              const isCurrent = idx === currentIdx;
              const isAnswered = Boolean(answers[q.id]);
              return (
                <button
                  key={q.id}
                  onClick={() => setCurrentIdx(idx)}
                  className={`h-9 rounded-lg text-xs font-bold border transition ${
                    isCurrent
                      ? "bg-brand-600 text-white border-brand-600 ring-2 ring-brand-500/30"
                      : isAnswered
                      ? "bg-emerald-50 text-emerald-700 border-emerald-300"
                      : "bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100"
                  }`}
                >
                  {idx + 1}
                </button>
              );
            })}
          </div>
          <div className="pt-3 border-t border-slate-100 text-[11px] text-slate-500 space-y-1">
            <p>• Timer is server-synced and continues if you refresh the page.</p>
            <p>• Correct answers stay hidden until grading & release.</p>
            <p>• Duplicate submissions are blocked automatically.</p>
          </div>
        </aside>
      </main>

      <Modal open={confirmOpen} onClose={() => setConfirmOpen(false)} title="Confirm Final Submission">
        <div className="space-y-4">
          {answeredCount < questions.length && (
            <div className="flex items-start gap-2.5 rounded-lg bg-amber-50 border border-amber-200 p-3 text-xs text-amber-800">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>
                You have <strong>{questions.length - answeredCount}</strong> unanswered question(s).
              </span>
            </div>
          )}
          <p className="text-sm text-slate-600">
            Once submitted, your answers will be locked and graded on the server. You cannot re-attempt this assessment.
          </p>
          <div className="flex justify-end gap-2">
            <button onClick={() => setConfirmOpen(false)} className="btn-secondary">Back to Test</button>
            <button onClick={() => submitAttempt(false)} disabled={submitting} className="btn-success">
              {submitting ? "Grading..." : "Confirm & Submit"}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
