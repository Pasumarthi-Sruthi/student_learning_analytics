import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ClipboardCheck, Eye, EyeOff, Plus } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, EmptyState, Modal, PageHeader, Spinner } from "../../components/common/UI";

export default function InstructorAssessments() {
  const navigate = useNavigate();
  const [assessments, setAssessments] = useState([]);
  const [courses, setCourses] = useState([]);
  const [topics, setTopics] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    course: "",
    topic: "",
    title: "",
    description: "",
    difficulty: "MEDIUM",
    duration_minutes: 15,
    passing_marks: 2,
    release_mode: "IMMEDIATE",
  });

  const load = async () => {
    setLoading(true);
    try {
      const params = statusFilter ? { status: statusFilter } : {};
      const [aRes, cRes] = await Promise.all([
        api.get("/instructor/assessments/", { params }),
        api.get("/instructor/courses/"),
      ]);
      setAssessments(unwrapList(aRes.data));
      const cList = unwrapList(cRes.data);
      setCourses(cList);
      if (cList.length && !form.course) {
        setForm((f) => ({ ...f, course: cList[0].id }));
      }
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [statusFilter]);

  useEffect(() => {
    if (!form.course) return;
    api
      .get(`/instructor/courses/${form.course}/topics/`)
      .then((res) => {
        const list = unwrapList(res.data);
        setTopics(list);
        setForm((f) => ({ ...f, topic: list[0]?.id || "" }));
      })
      .catch(() => setTopics([]));
  }, [form.course]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      const { data } = await api.post("/instructor/assessments/", {
        ...form,
        topic: form.topic || null,
      });
      setModalOpen(false);
      navigate(`/instructor/assessments/${data.id}/review`);
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  const toggleReleaseResults = async (asm) => {
    try {
      const next = !asm.results_released;
      await api.post(`/instructor/assessments/${asm.id}/release-results/`, { released: next });
      setMsg({
        type: "success",
        text: next ? `Results released for "${asm.title}".` : `Results hidden for "${asm.title}".`,
      });
      load();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  return (
    <div>
      <PageHeader
        title="Assessments & AI Review"
        subtitle="Create assessments, generate AI draft questions, approve before publishing, and control result visibility."
        actions={
          <>
            <select className="input-field w-44" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              <option value="PENDING_REVIEW">Pending Review</option>
              <option value="DRAFT">Draft</option>
              <option value="PUBLISHED">Published</option>
            </select>
            <button onClick={() => setModalOpen(true)} className="btn-primary">
              <Plus className="w-4 h-4" /> New Assessment
            </button>
          </>
        }
      />

      {msg && (
        <div className="mb-4">
          <Alert type={msg.type} message={msg.text} onClose={() => setMsg(null)} />
        </div>
      )}

      {loading ? (
        <Spinner />
      ) : assessments.length === 0 ? (
        <EmptyState icon={ClipboardCheck} title="No assessments yet" description="Create an assessment and use AI to generate draft MCQs." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {assessments.map((a) => (
            <div key={a.id} className="card p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2 mb-2.5">
                  <Badge status="INSTRUCTOR">{a.course_code}</Badge>
                  <Badge status={a.status} />
                  <Badge status={a.difficulty} />
                  <Badge status={a.release_mode === "IMMEDIATE" ? "IMMEDIATE" : "DRAFT"}>
                    {a.release_mode === "IMMEDIATE" ? "Auto-Release" : a.results_released ? "Released" : "Manual Hold"}
                  </Badge>
                </div>
                <h3 className="text-lg font-bold text-slate-900">{a.title}</h3>
                <p className="text-xs text-slate-500 mt-1">
                  {a.topic_name || "Mixed topics"} · {a.duration_minutes} mins · Pass: {a.passing_marks}/{a.total_marks}
                </p>

                <div className="mt-4 flex flex-wrap gap-3 text-xs">
                  <span className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 font-semibold">
                    {a.approved_count} Approved
                  </span>
                  <span className={`px-2.5 py-1 rounded-lg font-semibold ${a.draft_count > 0 ? "bg-amber-100 text-amber-800" : "bg-slate-100 text-slate-600"}`}>
                    {a.draft_count} Draft
                  </span>
                  <span className="px-2.5 py-1 rounded-lg bg-rose-50 text-rose-700 font-semibold">
                    {a.rejected_count} Rejected
                  </span>
                  <span className="px-2.5 py-1 rounded-lg bg-sky-50 text-sky-700 font-semibold">
                    {a.attempt_count} Attempts
                  </span>
                </div>
              </div>

              <div className="pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2">
                <button
                  onClick={() => navigate(`/instructor/assessments/${a.id}/review`)}
                  className="btn-primary text-xs"
                >
                  <ClipboardCheck className="w-4 h-4" /> Review Studio
                </button>
                {a.status === "PUBLISHED" && a.release_mode === "MANUAL" && (
                  <button
                    onClick={() => toggleReleaseResults(a)}
                    className="btn-secondary text-xs"
                  >
                    {a.results_released ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                    {a.results_released ? "Hide Results" : "Release Results"}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Assessment">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="label-text">Course</label>
              <select className="input-field" required value={form.course} onChange={(e) => setForm({ ...form, course: e.target.value })}>
                {courses.map((c) => (
                  <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-text">Primary Topic</label>
              <select className="input-field" value={form.topic} onChange={(e) => setForm({ ...form, topic: e.target.value })}>
                <option value="">General / Mixed</option>
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div>
            <label className="label-text">Title</label>
            <input className="input-field" required placeholder="e.g., SQL Joins & Indexing Quiz" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div className="grid sm:grid-cols-3 gap-4">
            <div>
              <label className="label-text">Difficulty</label>
              <select className="input-field" value={form.difficulty} onChange={(e) => setForm({ ...form, difficulty: e.target.value })}>
                <option value="EASY">Easy</option>
                <option value="MEDIUM">Medium</option>
                <option value="HARD">Hard</option>
              </select>
            </div>
            <div>
              <label className="label-text">Duration (min)</label>
              <input type="number" min={1} max={240} className="input-field" value={form.duration_minutes} onChange={(e) => setForm({ ...form, duration_minutes: Number(e.target.value) })} />
            </div>
            <div>
              <label className="label-text">Release Mode</label>
              <select className="input-field" value={form.release_mode} onChange={(e) => setForm({ ...form, release_mode: e.target.value })}>
                <option value="IMMEDIATE">Immediate</option>
                <option value="MANUAL">Manual Hold</option>
              </select>
            </div>
          </div>
          <div>
            <label className="label-text">Description</label>
            <textarea className="input-field" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create & Open Studio</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
