import React, { useState } from "react";
import {
  FiUpload,
  FiSend,
  FiChevronDown,
  FiChevronUp,
  FiLoader,
  FiCopy,
} from "react-icons/fi";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { okaidia } from "react-syntax-highlighter/dist/esm/styles/prism";

export default function App() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState(null);
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [expanded, setExpanded] = useState(true);

  const doIngest = async () => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    setLoading(true);
    try {
      const res = await fetch("http://localhost:8000/ingest_file", {
        method: "POST",
        body: fd,
      });
      const j = await res.json();
      setAnswer({ answer: `✅ Ingested ${j.chunks} chunks` });
    } catch (err) {
      setAnswer({ answer: "❌ Error ingesting file" });
    }
    setLoading(false);
  };

  const ask = async () => {
    if (!question) return;
    setLoading(true);
    try {
      const res = await fetch("http://localhost:8000/query", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const j = await res.json();
      setAnswer(j);
    } catch (err) {
      setAnswer({ answer: "❌ Error querying AI" });
    }
    setLoading(false);
  };

  const copyText = (text) => {
    navigator.clipboard.writeText(text);
  };

  return (
    <div className="min-h-screen bg-gray-900 p-6 font-sans text-gray-100">
      <div className="max-w-5xl mx-auto bg-gray-800 rounded-3xl shadow-2xl p-8">
        <h1 className="text-4xl font-bold mb-6 text-center text-blue-400">
          AI Log Analyzer
        </h1>

        {/* File Upload */}
        <div className="flex items-center gap-4 mb-6">
          <input
            type="file"
            onChange={(e) => setFile(e.target.files[0])}
            className="flex-1 border border-gray-700 rounded px-3 py-2 bg-gray-900 text-gray-100"
          />
          <button
            className="flex items-center bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 transition disabled:opacity-50"
            onClick={doIngest}
            disabled={loading}
          >
            {loading ? <FiLoader className="animate-spin mr-2" /> : <FiUpload className="mr-2" />}
            {loading ? "Processing..." : "Ingest"}
          </button>
        </div>

        {/* Query */}
        <div className="flex mb-6">
          <input
            type="text"
            placeholder="Ask about logs..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && ask()}
            className="flex-1 border border-gray-700 rounded-l px-4 py-2 bg-gray-900 text-gray-100 focus:outline-none focus:ring-2 focus:ring-blue-400"
          />
          <button
            className="bg-green-600 text-white px-4 py-2 rounded-r flex items-center hover:bg-green-700 transition disabled:opacity-50"
            onClick={ask}
            disabled={loading}
          >
            {loading ? <FiLoader className="animate-spin mr-2" /> : <FiSend className="mr-2" />}
            {loading ? "Querying..." : "Ask"}
          </button>
        </div>

        {/* Answer */}
        {answer && (
          <div className="space-y-4">
            <div className="bg-gray-700 p-4 rounded-xl shadow-inner border-l-4 border-blue-500 relative">
              <h2 className="font-semibold text-xl mb-2 text-blue-200 flex justify-between">
                AI Answer
                <button
                  onClick={() => copyText(answer.answer)}
                  className="text-gray-400 hover:text-white"
                >
                  <FiCopy />
                </button>
              </h2>
              <p className="whitespace-pre-wrap text-gray-100">{answer.answer}</p>
            </div>

            {answer.evidence && answer.evidence.length > 0 && (
              <div className="bg-gray-700 p-4 rounded-xl shadow-inner border-l-4 border-yellow-500">
                <div
                  className="flex justify-between items-center cursor-pointer"
                  onClick={() => setExpanded(!expanded)}
                >
                  <h3 className="font-semibold text-lg text-yellow-200">
                    Evidence ({answer.evidence.length})
                  </h3>
                  {expanded ? <FiChevronUp /> : <FiChevronDown />}
                </div>
                {expanded && (
                  <div className="max-h-80 overflow-y-auto space-y-2 mt-2">
                    {answer.evidence.map((e, i) => (
                      <SyntaxHighlighter
                        key={i}
                        language="text"
                        style={okaidia}
                        customStyle={{
                          margin: 0,
                          padding: "8px",
                          borderRadius: "8px",
                          backgroundColor: "#2d2d2d",
                        }}
                      >
                        {e.text}
                      </SyntaxHighlighter>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
