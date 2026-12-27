import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Check,
  CheckCheck,
  Edit3,
  Plus,
  Rocket,
  Sparkles,
  Trash2,
  X,
  Eye,
  EyeOff,
} from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, Modal, PageHeader, Spinner } from "../../components/common/UI";

const EMPTY_Q = {
  topic: "",
  question_text: "",
  option_a: "",
  option_b: "",
  option_c: "",
  option_d: "",
  correct_option: "A",
  explanation: "",
  difficulty: "MEDIUM",
  marks: 1,
};

export default function InstructorReviewStudio() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [assessment, setAssessment] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [topics, setTopics] = useState([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState(null);

  const [aiTopic, setAiTopic] = useState("");
  const [aiDifficulty, setAiDifficulty] = useState("MEDIUM");
  const [aiCount, setAiCount] = useState(5);
  const [aiNotes, setAiNotes] = useState("");
  const [generating, setGenerating] = useState(false);

  const [editingQ, setEditingQ] = useState(null);
  const [qModal, setQModal] = useState(false);
  const [qForm, setQForm] = useState(EMPTY_Q);

  const [pubDuration, setPubDuration] = useState(15);
  const [pubPassing, setPubPassing] = useState(0);
  const [pubReleaseMode, setPubReleaseMode] = useState("IMMEDIATE");
  const [publishing, setPublishing] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [aRes, qRes] = await Promise.all([
        api.get(`/instructor/assessments/${id}/`),
        api.get(`/instructor/assessments/${id}/questions/`),
      ]);
      const aData = aRes.data;
      setAssessment(aData);
      setQuestions(qRes.data);
      setPubDuration(aData.duration_minutes);
      setPubPassing(aData.passing_marks);
      setPubReleaseMode(aData.release_mode);
      setAiDifficulty(aData.difficulty);

      const tRes = await api.get(`/instructor/courses/${aData.course}/topics/`);
      const tList = unwrapList(tRes.data);
      setTopics(tList);
      setAiTopic(aData.topic || tList[0]?.id || "");
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [id]);

  const handleGenerateAI = async (e) => {
    e.preventDefault();
    setGenerating(true);
    setMsg(null);
    try {
      const { data } = await api.post(`/instructor/assessments/${id}/generate-ai/`, {
        topic: aiTopic,
        difficulty: aiDifficulty,
        question_count: Number(aiCount),
        notes: aiNotes,
      });
      setMsg({
        type: "success",
        text: `${data.detail} (${data.provider}/${data.model_name}, ${data.latency_ms}ms)`,
      });
      setAiNotes("");
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setGenerating(false);
    }
  };

  const reviewQuestion = async (qId, action) => {
    try {
      await api.post(`/instructor/questions/${qId}/review/`, { action });
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  const bulkApproveDrafts = async () => {
    try {
      const { data } = await api.post(`/instructor/assessments/${id}/bulk-review/`, { action: "APPROVE" });
      setMsg({ type: "success", text: data.detail });
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  const handlePublish = async () => {
    setPublishing(true);
    setMsg(null);
    try {
      const { data } = await api.post(`/instructor/assessments/${id}/publish/`, {
        duration_minutes: Number(pubDuration),
        passing_marks: Number(pubPassing),
        release_mode: pubReleaseMode,
      });
      setMsg({ type: "success", text: data.detail });
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setPublishing(false);
    }
  };

  const toggleRelease = async () => {
    try {
      const next = !assessment.results_released;
      const { data } = await api.post(`/instructor/assessments/${id}/release-results/`, { released: next });
      setMsg({ type: "success", text: data.detail });
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  const openEditQ = (q) => {
    setEditingQ(q);
    setQForm({
      topic: q.topic,
      question_text: q.question_text,
      option_a: q.option_a,
      option_b: q.option_b,
      option_c: q.option_c,
      option_d: q.option_d,
      correct_option: q.correct_option,
      explanation: q.explanation || "",
      difficulty: q.difficulty,
      marks: q.marks,
    });
    setQModal(true);
  };

  const openNewQ = () => {
    setEditingQ(null);
    setQForm({ ...EMPTY_Q, topic: aiTopic || topics[0]?.id || "" });
    setQModal(true);
  };

  const saveQuestion = async (e) => {
    e.preventDefault();
    try {
      if (editingQ) {
        await api.patch(`/instructor/questions/${editingQ.id}/`, qForm);
        setMsg({ type: "success", text: "Question updated." });
      } else {
        await api.post("/instructor/questions/", { ...qForm, assessment: id });
        setMsg({ type: "success", text: "Manual question added & approved." });
      }
      setQModal(false);
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  const deleteQuestion = async (qId) => {
    if (!window.confirm("Delete this question?")) return;
    try {
      await api.delete(`/instructor/questions/${qId}/`);
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  if (loading) return <Spinner label="Loading review studio..." />;
  if (!assessment) return <Alert type="error" message="Assessment not found." />;

  const draftCount = questions.filter((q) => q.review_status === "DRAFT").length;
  const approvedCount = questions.filter((q) => q.review_status === "APPROVED").length;
  const canPublish = approvedCount >= 1 && draftCount === 0;

  return (
    <div>
      <button onClick={() => navigate("/instructor/assessments")} className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-brand-600 mb-3">
        <ArrowLeft className="w-4 h-4" /> Back to Assessments
      </button>

      <PageHeader
        title={assessment.title}
        subtitle={`${assessment.course_code} — ${assessment.course_title}`}
        actions={
          <>
            <Badge status={assessment.status} />
            {assessment.status === "PUBLISHED" && assessment.release_mode === "MANUAL" && (
              <button onClick={toggleRelease} className="btn-secondary">
                {assessment.results_released ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                {assessment.results_released ? "Hide Results" : "Release Results"}
              </button>
            )}
            <button onClick={openNewQ} className="btn-secondary">
              <Plus className="w-4 h-4" /> Add Manual Q
            </button>
          </>
        }
      />

      {msg && (
        <div className="mb-4">
          <Alert type={msg.type} message={msg.text} onClose={() => setMsg(null)} />
        </div>
      )}

      {/* AI Generator & Publish Control Strip */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5 mb-6">
        <form onSubmit={handleGenerateAI} className="card p-5 xl:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-brand-600" /> AI Question Generator
            </h2>
            <span className="text-xs text-slate-500">Uses course materials automatically · Outputs DRAFT for review</span>
          </div>
          <div className="grid sm:grid-cols-4 gap-3">
            <div className="sm:col-span-2">
              <label className="label-text">Topic</label>
              <select className="input-field" required value={aiTopic} onChange={(e) => setAiTopic(e.target.value)}>
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-text">Difficulty</label>
              <select className="input-field" value={aiDifficulty} onChange={(e) => setAiDifficulty(e.target.value)}>
                <option value="EASY">Easy</option>
                <option value="MEDIUM">Medium</option>
                <option value="HARD">Hard</option>
              </select>
            </div>
            <div>
              <label className="label-text">Count</label>
              <input type="number" min={1} max={15} className="input-field" value={aiCount} onChange={(e) => setAiCount(e.target.value)} />
            </div>
          </div>
          <div className="flex flex-col sm:flex-row gap-3">
            <input
              className="input-field flex-1"
              placeholder="Optional focus instructions (e.g., focus on BCNF edge cases)..."
              value={aiNotes}
              onChange={(e) => setAiNotes(e.target.value)}
            />
            <button type="submit" disabled={generating || !aiTopic} className="btn-primary shrink-0">
              <Sparkles className="w-4 h-4" />
              {generating ? "Generating..." : "Generate Draft MCQs"}
            </button>
          </div>
        </form>

        <div className="card p-5 space-y-3 bg-slate-900 text-white border-slate-800">
          <h2 className="text-sm font-bold flex items-center gap-2">
            <Rocket className="w-4 h-4 text-emerald-400" /> Publication Gate
          </h2>
          <div className="grid grid-cols-3 gap-2 text-center text-xs">
            <div className="rounded-lg bg-white/10 p-2">
              <p className="text-lg font-bold text-emerald-400">{approvedCount}</p>
              <p className="text-slate-300">Approved</p>
            </div>
            <div className="rounded-lg bg-white/10 p-2">
              <p className={`text-lg font-bold ${draftCount ? "text-amber-400" : "text-slate-300"}`}>{draftCount}</p>
              <p className="text-slate-300">Draft</p>
            </div>
            <div className="rounded-lg bg-white/10 p-2">
              <p className="text-lg font-bold text-sky-300">{assessment.total_marks}</p>
              <p className="text-slate-300">Marks</p>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div>
              <label className="block text-slate-400 mb-1">Duration (m)</label>
              <input type="number" min={1} className="w-full rounded-lg bg-slate-800 border border-slate-700 px-2.5 py-1.5 text-white" value={pubDuration} onChange={(e) => setPubDuration(e.target.value)} />
            </div>
            <div>
              <label className="block text-slate-400 mb-1">Pass Marks</label>
              <input type="number" min={0} step="0.5" className="w-full rounded-lg bg-slate-800 border border-slate-700 px-2.5 py-1.5 text-white" value={pubPassing} onChange={(e) => setPubPassing(e.target.value)} />
            </div>
          </div>
          <div className="text-xs">
            <label className="block text-slate-400 mb-1">Result Release Mode</label>
            <select className="w-full rounded-lg bg-slate-800 border border-slate-700 px-2.5 py-1.5 text-white" value={pubReleaseMode} onChange={(e) => setPubReleaseMode(e.target.value)}>
              <option value="IMMEDIATE">Immediate on Submit</option>
              <option value="MANUAL">Manual Instructor Release</option>
            </select>
          </div>
          <button
            onClick={handlePublish}
            disabled={!canPublish || publishing}
            className="btn-success w-full py-2"
            title={!canPublish ? "Approve >=1 question and clear all drafts first" : ""}
          >
            <Rocket className="w-4 h-4" />
            {publishing ? "Publishing..." : assessment.status === "PUBLISHED" ? "Update & Re-Publish" : "Publish Assessment"}
          </button>
          {!canPublish && (
            <p className="text-[11px] text-amber-300">
              {approvedCount === 0
                ? "Approve at least 1 question to publish."
                : `Review remaining ${draftCount} draft question(s) first.`}
            </p>
          )}
        </div>
      </div>

      {/* Review Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <h2 className="text-base font-bold text-slate-900">Questions ({questions.length})</h2>
        {draftCount > 0 && (
          <button onClick={bulkApproveDrafts} className="btn-success text-xs">
            <CheckCheck className="w-4 h-4" /> Approve All Drafts ({draftCount})
          </button>
        )}
      </div>

      {/* Question Cards */}
      <div className="space-y-4">
        {questions.length === 0 ? (
          <div className="card p-10 text-center text-sm text-slate-500">
            No questions yet. Use the AI Question Generator above or click “Add Manual Q”.
          </div>
        ) : (
          questions.map((q, idx) => (
            <div key={q.id} className="card p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-bold text-slate-500">Q{idx + 1}</span>
                  <Badge status={q.review_status} />
                  <Badge status={q.source} />
                  <Badge status={q.difficulty} />
                  <span className="text-xs text-slate-500">{q.topic_name} · {q.marks} pt</span>
                  {q.edited_by_instructor && <span className="text-[11px] text-brand-600 font-medium">Edited</span>}
                </div>
                <div className="flex items-center gap-1.5">
                  {q.review_status !== "APPROVED" && (
                    <button onClick={() => reviewQuestion(q.id, "APPROVE")} className="btn-success text-xs px-2.5 py-1.5">
                      <Check className="w-3.5 h-3.5" /> Approve
                    </button>
                  )}
                  {q.review_status !== "REJECTED" && (
                    <button onClick={() => reviewQuestion(q.id, "REJECT")} className="btn-secondary text-xs px-2.5 py-1.5 text-rose-600 border-rose-200 hover:bg-rose-50">
                      <X className="w-3.5 h-3.5" /> Reject
                    </button>
                  )}
                  <button onClick={() => openEditQ(q)} className="p-1.5 rounded-lg text-slate-600 hover:bg-slate-100" title="Edit">
                    <Edit3 className="w-4 h-4" />
                  </button>
                  <button onClick={() => deleteQuestion(q.id)} className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50" title="Delete">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <p className="text-sm font-semibold text-slate-900">{q.question_text}</p>

              <div className="grid sm:grid-cols-2 gap-2">
                {["A", "B", "C", "D"].map((letter) => {
                  const text = q[`option_${letter.toLowerCase()}`];
                  const isCorrect = q.correct_option === letter;
                  return (
                    <div
                      key={letter}
                      className={`rounded-lg border px-3 py-2 text-sm flex items-center gap-2 ${
                        isCorrect
                          ? "border-emerald-300 bg-emerald-50 text-emerald-900 font-semibold"
                          : "border-slate-200 bg-slate-50/50 text-slate-700"
                      }`}
                    >
                      <span className={`w-6 h-6 rounded-md text-xs font-bold flex items-center justify-center shrink-0 ${isCorrect ? "bg-emerald-600 text-white" : "bg-slate-200 text-slate-600"}`}>
                        {letter}
                      </span>
                      <span>{text}</span>
                    </div>
                  );
                })}
              </div>

              {q.explanation && (
                <p className="text-xs text-slate-600 bg-slate-50 rounded-lg px-3 py-2 border border-slate-100">
                  <strong>Explanation:</strong> {q.explanation}
                </p>
              )}
            </div>
          ))
        )}
      </div>

      {/* Add/Edit Question Modal */}
      <Modal open={qModal} onClose={() => setQModal(false)} title={editingQ ? "Edit Question" : "Add Manual Question"} maxWidth="max-w-2xl">
        <form onSubmit={saveQuestion} className="space-y-4">
          <div className="grid sm:grid-cols-3 gap-4">
            <div>
              <label className="label-text">Topic</label>
              <select className="input-field" required value={qForm.topic} onChange={(e) => setQForm({ ...qForm, topic: e.target.value })}>
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-text">Correct Option</label>
              <select className="input-field" value={qForm.correct_option} onChange={(e) => setQForm({ ...qForm, correct_option: e.target.value })}>
                <option value="A">Option A</option>
                <option value="B">Option B</option>
                <option value="C">Option C</option>
                <option value="D">Option D</option>
              </select>
            </div>
            <div>
              <label className="label-text">Marks</label>
              <input type="number" step="0.5" min="0.5" className="input-field" value={qForm.marks} onChange={(e) => setQForm({ ...qForm, marks: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="label-text">Question Text</label>
            <textarea className="input-field" required rows={2} value={qForm.question_text} onChange={(e) => setQForm({ ...qForm, question_text: e.target.value })} />
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            {["a", "b", "c", "d"].map((l) => (
              <div key={l}>
                <label className="label-text">Option {l.toUpperCase()}</label>
                <input className="input-field" required value={qForm[`option_${l}`]} onChange={(e) => setQForm({ ...qForm, [`option_${l}`]: e.target.value })} />
              </div>
            ))}
          </div>
          <div>
            <label className="label-text">Explanation (shown after results release)</label>
            <textarea className="input-field" rows={2} value={qForm.explanation} onChange={(e) => setQForm({ ...qForm, explanation: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setQModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Question</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
