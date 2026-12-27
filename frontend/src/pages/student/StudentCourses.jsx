import React, { useEffect, useState } from "react";
import { BookOpen, ExternalLink, FileText } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, EmptyState, PageHeader, Spinner } from "../../components/common/UI";

export default function StudentCourses() {
  const [courses, setCourses] = useState([]);
  const [selected, setSelected] = useState(null);
  const [topics, setTopics] = useState([]);
  const [materials, setMaterials] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/student/courses/")
      .then((res) => {
        const list = unwrapList(res.data);
        setCourses(list);
        if (list.length) setSelected(list[0]);
      })
      .catch((err) => setError(getApiErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selected) return;
    Promise.all([
      api.get(`/student/courses/${selected.id}/topics/`),
      api.get(`/student/courses/${selected.id}/materials/`),
    ])
      .then(([tRes, mRes]) => {
        setTopics(tRes.data);
        setMaterials(mRes.data);
      })
      .catch((err) => setError(getApiErrorMessage(err)));
  }, [selected]);

  if (loading) return <Spinner label="Loading your enrolled courses..." />;
  if (error) return <Alert type="error" message={error} />;

  if (!courses.length) {
    return (
      <EmptyState
        icon={BookOpen}
        title="Not enrolled in any courses yet"
        description="Contact your administrator to be enrolled in courses."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="My Enrolled Courses"
        subtitle="Access topics and study materials strictly for your enrolled courses."
      />

      <div className="flex flex-wrap gap-2 mb-6">
        {courses.map((c) => (
          <button
            key={c.id}
            onClick={() => setSelected(c)}
            className={`px-4 py-2 rounded-xl text-sm font-semibold border transition ${
              selected?.id === c.id
                ? "bg-brand-600 text-white border-brand-600 shadow-sm"
                : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
            }`}
          >
            {c.code} — {c.title}
          </button>
        ))}
      </div>

      {selected && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="card p-5 space-y-4">
            <div>
              <Badge status="STUDENT">{selected.code}</Badge>
              <h2 className="mt-2 text-lg font-bold text-slate-900">{selected.title}</h2>
              <p className="mt-1 text-sm text-slate-500">{selected.description}</p>
              <p className="mt-2 text-xs text-slate-600">
                Instructor: <strong>{selected.instructor_name}</strong>
              </p>
            </div>
            <div className="pt-3 border-t border-slate-100">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5">Topics ({topics.length})</h3>
              <div className="space-y-2">
                {topics.map((t) => (
                  <div key={t.id} className="rounded-lg bg-slate-50 border border-slate-200/70 p-3">
                    <p className="text-sm font-semibold text-slate-900">{t.name}</p>
                    {t.description && <p className="text-xs text-slate-500 mt-0.5">{t.description}</p>}
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="card p-5 lg:col-span-2">
            <h2 className="text-base font-semibold text-slate-900 mb-4">Learning Materials ({materials.length})</h2>
            {materials.length === 0 ? (
              <p className="text-sm text-slate-400 py-10 text-center">No materials uploaded yet for this course.</p>
            ) : (
              <div className="space-y-3">
                {materials.map((m) => (
                  <div key={m.id} className="rounded-xl border border-slate-200 p-4 flex items-center justify-between gap-4 hover:bg-slate-50/70 transition">
                    <div className="flex items-start gap-3 min-w-0">
                      <div className="w-9 h-9 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
                        <FileText className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-sm font-semibold text-slate-900">{m.title}</p>
                          <Badge status="AI">{m.material_type}</Badge>
                          {m.topic_name && <Badge status="DRAFT">{m.topic_name}</Badge>}
                        </div>
                        {m.description && <p className="text-xs text-slate-500 mt-1">{m.description}</p>}
                      </div>
                    </div>
                    {(m.file_url || m.external_url) && (
                      <a
                        href={m.file_url || m.external_url}
                        target="_blank"
                        rel="noreferrer"
                        className="btn-secondary text-xs shrink-0"
                      >
                        <ExternalLink className="w-3.5 h-3.5" /> Open
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
