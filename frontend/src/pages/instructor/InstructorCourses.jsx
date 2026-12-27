import React, { useEffect, useState } from "react";
import { BookOpen, ExternalLink, FileText, Plus, Trash2, Upload } from "lucide-react";
import api, { getApiErrorMessage, unwrapList } from "../../api/client";
import { Alert, Badge, EmptyState, Modal, PageHeader, Spinner } from "../../components/common/UI";

export default function InstructorCourses() {
  const [courses, setCourses] = useState([]);
  const [selectedCourse, setSelectedCourse] = useState(null);
  const [topics, setTopics] = useState([]);
  const [materials, setMaterials] = useState([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState(null);

  const [topicModal, setTopicModal] = useState(false);
  const [topicForm, setTopicForm] = useState({ name: "", description: "", order_index: 1 });

  const [matModal, setMatModal] = useState(false);
  const [matForm, setMatForm] = useState({
    title: "",
    description: "",
    topic: "",
    material_type: "PDF",
    external_url: "",
    file: null,
  });
  const [uploading, setUploading] = useState(false);

  const loadCourses = async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/instructor/courses/");
      const list = unwrapList(data);
      setCourses(list);
      if (list.length && !selectedCourse) {
        setSelectedCourse(list[0]);
      }
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setLoading(false);
    }
  };

  const loadCourseDetails = async (courseId) => {
    try {
      const [tRes, mRes] = await Promise.all([
        api.get(`/instructor/courses/${courseId}/topics/`),
        api.get("/instructor/materials/", { params: { course: courseId, page_size: 50 } }),
      ]);
      setTopics(unwrapList(tRes.data));
      setMaterials(unwrapList(mRes.data));
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  useEffect(() => {
    loadCourses();
  }, []);

  useEffect(() => {
    if (selectedCourse) loadCourseDetails(selectedCourse.id);
  }, [selectedCourse]);

  const handleAddTopic = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/instructor/courses/${selectedCourse.id}/topics/`, topicForm);
      setMsg({ type: "success", text: `Added topic "${topicForm.name}".` });
      setTopicModal(false);
      setTopicForm({ name: "", description: "", order_index: topics.length + 1 });
      loadCourseDetails(selectedCourse.id);
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  const handleUploadMaterial = async (e) => {
    e.preventDefault();
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("course", selectedCourse.id);
      if (matForm.topic) fd.append("topic", matForm.topic);
      fd.append("title", matForm.title);
      fd.append("description", matForm.description);
      fd.append("material_type", matForm.material_type);
      if (matForm.material_type === "LINK") {
        fd.append("external_url", matForm.external_url);
      } else if (matForm.file) {
        fd.append("file", matForm.file);
      }
      await api.post("/instructor/materials/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setMsg({ type: "success", text: "Learning material uploaded & indexed for AI generation." });
      setMatModal(false);
      setMatForm({ title: "", description: "", topic: "", material_type: "PDF", external_url: "", file: null });
      loadCourseDetails(selectedCourse.id);
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteMaterial = async (id) => {
    if (!window.confirm("Remove this learning material?")) return;
    try {
      await api.delete(`/instructor/materials/${id}/`);
      loadCourseDetails(selectedCourse.id);
    } catch (err) {
      setMsg({ type: "error", text: getApiErrorMessage(err) });
    }
  };

  if (loading) return <Spinner label="Loading courses..." />;
  if (!courses.length) {
    return (
      <EmptyState
        icon={BookOpen}
        title="No courses assigned yet"
        description="Ask an administrator to assign you as the instructor for a course."
      />
    );
  }

  return (
    <div>
      <PageHeader
        title="Courses & Learning Materials"
        subtitle="Upload PDF, DOCX, TXT notes or reference links — text is extracted automatically for AI MCQ generation."
      />

      {msg && (
        <div className="mb-4">
          <Alert type={msg.type} message={msg.text} onClose={() => setMsg(null)} />
        </div>
      )}

      {/* Course Selector Pills */}
      <div className="flex flex-wrap gap-2 mb-6">
        {courses.map((c) => (
          <button
            key={c.id}
            onClick={() => setSelectedCourse(c)}
            className={`px-4 py-2 rounded-xl text-sm font-semibold border transition ${
              selectedCourse?.id === c.id
                ? "bg-brand-600 text-white border-brand-600 shadow-sm"
                : "bg-white text-slate-700 border-slate-200 hover:bg-slate-50"
            }`}
          >
            {c.code} — {c.title}
          </button>
        ))}
      </div>

      {selectedCourse && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Topics Column */}
          <div className="card p-5">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold text-slate-900">Topics ({topics.length})</h2>
              <button onClick={() => setTopicModal(true)} className="btn-secondary text-xs px-3 py-1.5">
                <Plus className="w-3.5 h-3.5" /> Topic
              </button>
            </div>
            {topics.length === 0 ? (
              <p className="text-sm text-slate-400 py-6 text-center">No topics yet.</p>
            ) : (
              <div className="space-y-2.5">
                {topics.map((t) => (
                  <div key={t.id} className="rounded-xl border border-slate-200 p-3.5 bg-slate-50/60">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-900">{t.name}</p>
                      <span className="text-xs text-slate-500">{t.material_count} mat.</span>
                    </div>
                    {t.description && <p className="mt-1 text-xs text-slate-500">{t.description}</p>}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Learning Materials Column */}
          <div className="card p-5 lg:col-span-2">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold text-slate-900">Learning Materials ({materials.length})</h2>
              <button onClick={() => setMatModal(true)} className="btn-primary text-xs px-3.5 py-2">
                <Upload className="w-3.5 h-3.5" /> Upload Material
              </button>
            </div>
            {materials.length === 0 ? (
              <p className="text-sm text-slate-400 py-10 text-center">
                No materials uploaded for {selectedCourse.code} yet.
              </p>
            ) : (
              <div className="space-y-3">
                {materials.map((m) => (
                  <div key={m.id} className="rounded-xl border border-slate-200 p-4 flex items-start justify-between gap-4 hover:bg-slate-50/50 transition">
                    <div className="flex items-start gap-3 min-w-0">
                      <div className="w-9 h-9 rounded-lg bg-brand-50 text-brand-600 flex items-center justify-center shrink-0">
                        <FileText className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-sm font-semibold text-slate-900">{m.title}</p>
                          <Badge status="AI">{m.material_type}</Badge>
                          {m.topic_name && <Badge status="DRAFT">{m.topic_name}</Badge>}
                          {m.has_extracted_text && (
                            <span className="text-[11px] font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-full px-2 py-0.5">
                              AI-Indexed
                            </span>
                          )}
                        </div>
                        {m.description && <p className="mt-1 text-xs text-slate-500">{m.description}</p>}
                        {m.extracted_preview && (
                          <p className="mt-1.5 text-xs text-slate-400 italic line-clamp-1">
                            Context: {m.extracted_preview}
                          </p>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      {(m.file_url || m.external_url) && (
                        <a
                          href={m.file_url || m.external_url}
                          target="_blank"
                          rel="noreferrer"
                          className="p-2 text-slate-500 hover:text-brand-600 rounded-lg hover:bg-slate-100"
                          title="Open resource"
                        >
                          <ExternalLink className="w-4 h-4" />
                        </a>
                      )}
                      <button
                        onClick={() => handleDeleteMaterial(m.id)}
                        className="p-2 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50"
                        title="Delete"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      <Modal open={topicModal} onClose={() => setTopicModal(false)} title={`Add Topic — ${selectedCourse?.code}`}>
        <form onSubmit={handleAddTopic} className="space-y-4">
          <div>
            <label className="label-text">Topic Name</label>
            <input className="input-field" required value={topicForm.name} onChange={(e) => setTopicForm({ ...topicForm, name: e.target.value })} />
          </div>
          <div>
            <label className="label-text">Description / Syllabus Notes</label>
            <textarea className="input-field" rows={3} value={topicForm.description} onChange={(e) => setTopicForm({ ...topicForm, description: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setTopicModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Topic</button>
          </div>
        </form>
      </Modal>

      <Modal open={matModal} onClose={() => setMatModal(false)} title={`Upload Learning Material — ${selectedCourse?.code}`}>
        <form onSubmit={handleUploadMaterial} className="space-y-4">
          <div>
            <label className="label-text">Title</label>
            <input className="input-field" required value={matForm.title} onChange={(e) => setMatForm({ ...matForm, title: e.target.value })} />
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="label-text">Topic (recommended)</label>
              <select className="input-field" value={matForm.topic} onChange={(e) => setMatForm({ ...matForm, topic: e.target.value })}>
                <option value="">General course material</option>
                {topics.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label-text">Material Type</label>
              <select className="input-field" value={matForm.material_type} onChange={(e) => setMatForm({ ...matForm, material_type: e.target.value })}>
                <option value="PDF">PDF Document</option>
                <option value="TXT">Text Notes (.txt)</option>
                <option value="DOCX">Word Document (.docx)</option>
                <option value="LINK">External Reference Link</option>
              </select>
            </div>
          </div>
          {matForm.material_type === "LINK" ? (
            <div>
              <label className="label-text">External URL</label>
              <input type="url" className="input-field" required placeholder="https://..." value={matForm.external_url} onChange={(e) => setMatForm({ ...matForm, external_url: e.target.value })} />
            </div>
          ) : (
            <div>
              <label className="label-text">Upload File (PDF, TXT, or DOCX — max 10 MB)</label>
              <input
                type="file"
                required
                accept=".pdf,.txt,.docx"
                className="block w-full text-sm text-slate-600 file:mr-3 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-brand-50 file:text-brand-700 hover:file:bg-brand-100"
                onChange={(e) => setMatForm({ ...matForm, file: e.target.files?.[0] || null })}
              />
            </div>
          )}
          <div>
            <label className="label-text">Description</label>
            <textarea className="input-field" rows={2} value={matForm.description} onChange={(e) => setMatForm({ ...matForm, description: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setMatModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={uploading} className="btn-primary">
              {uploading ? "Uploading..." : "Upload"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
