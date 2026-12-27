import React, { useEffect, useState } from "react";
import { Send, Sparkles } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, PageHeader, Spinner } from "../../components/common/UI";

export default function StudentRequestTest() {
  const [courses, setCourses] = useState([]);
  const [topics, setTopics] = useState([]);
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [msg, setMsg] = useState(null);

  const [form, setForm] = useState({
    course: "",
    topic: "",
    difficulty: "MEDIUM",
    question_count: 5,
    duration_minutes: 15,
    notes: "",
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [cRes, rRes] = await Promise.all([
        api.get("/student/courses/"),
        api.get("/student/requests/"),
      ]);
      const cList = unwrapList(cRes.data);
      setCourses(cList);
      setRequests(unwrapList(rRes.data));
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
    loadAll();
  }, []);

  useEffect(() => {
    if (!form.course) return;
    api
      .get(`/student/courses/${form.course}/topics/`)
      .then((res) => {
        setTopics(res.data);
        setForm((f) => ({ ...f, topic: res.data[0]?.id || "" }));
      })
      .catch(() => setTopics([]));
  }, [form.course]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setMsg(null);
    try {
      const { data } = await api.post("/student/requests/", {
        ...form,
        question_count: Number(form.question_count),
        duration_minutes: Number(form.duration_minutes),
      });
      setMsg({
        type: data.warning ? "warning" : "success",
        text:
          data.warning ||
          "AI generated draft questions and sent them to your instructor for review. Once approved & published, the test will appear under Assessments!",
      });
      setForm((f) => ({ ...f, notes: "" }));
      loadAll();
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Request an AI-Generated Assessment"
        subtitle="Select an enrolled course and topic. AI drafts questions grounded in course materials — your instructor reviews & approves them before publishing."
      />

      {msg && (
        <div className="mb-5">
          <Alert type={msg.type} message={msg.text} onClose={() => setMsg(null)} />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        <form onSubmit={handleSubmit} className="card p-6 lg:col-span-2 space-y-4 h-fit">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-brand-600" /> New Test Request
          </h2>
          <div>
            <label className="label-text">Enrolled Course</label>
            <select className="input-field" required value={form.course} onChange={(e) => setForm({ ...form, course: e.target.value })}>
              {courses.map((c) => (
                <option key={c.id} value={c.id}>{c.code} — {c.title}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label-text">Topic</label>
            <select className="input-field" required value={form.topic} onChange={(e) => setForm({ ...form, topic: e.target.value })}>
              {topics.map((t) => (
                <option key={t.id} value={t.id}>{t.name}</option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="label-text">Difficulty</label>
              <select className="input-field" value={form.difficulty} onChange={(e) => setForm({ ...form, difficulty: e.target.value })}>
                <option value="EASY">Easy</option>
                <option value="MEDIUM">Medium</option>
                <option value="HARD">Hard</option>
              </select>
            </div>
            <div>
              <label className="label-text">Questions</label>
              <input type="number" min={3} max={25} className="input-field" value={form.question_count} onChange={(e) => setForm({ ...form, question_count: e.target.value })} />
            </div>
            <div>
              <label className="label-text">Mins</label>
              <input type="number" min={5} max={120} className="input-field" value={form.duration_minutes} onChange={(e) => setForm({ ...form, duration_minutes: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="label-text">Focus Notes (optional)</label>
            <textarea className="input-field" rows={3} placeholder="e.g., Focus on practical examples and edge cases..." value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>
          <button type="submit" disabled={submitting || !form.topic} className="btn-primary w-full py-2.5">
            <Send className="w-4 h-4" />
            {submitting ? "Generating Drafts for Review..." : "Submit Request"}
          </button>
        </form>

        <div className="lg:col-span-3 space-y-4">
          <h2 className="text-base font-bold text-slate-900">My Request Tracker ({requests.length})</h2>
          {requests.length === 0 ? (
            <div className="card p-8 text-center text-sm text-slate-500">
              You haven’t requested any practice tests yet.
            </div>
          ) : (
            requests.map((r) => (
              <div key={r.id} className="card p-5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge status="STUDENT">{r.course_code}</Badge>
                    <Badge status={r.difficulty} />
                  </div>
                  <Badge status={r.status} />
                </div>
                <h3 className="text-base font-bold text-slate-900">{r.topic_name}</h3>
                <p className="text-xs text-slate-500">
                  {r.question_count} questions · {r.duration_minutes} mins · Submitted {new Date(r.created_at).toLocaleString()}
                </p>
                {r.rejection_reason && (
                  <p className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
                    Instructor Note: {r.rejection_reason}
                  </p>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
