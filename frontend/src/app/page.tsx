"use client";

import { useEffect, useState, useCallback } from "react";

// ─── Types ───────────────────────────────────────────────────────────────────

interface CandidateListItem {
  code: string;
  name: string;
  decision: "Accept" | "Discussion" | "Decline" | "Pending" | "Withdrawal";
  background_category: string;
  is_international: boolean;
  impact_verticals: string[];
  skills: string[];
  work_experience_years?: number;
}

interface ApplicationAnswers {
  why_tsvf?: string;
  early_stage_company?: string;
  beyond_capital?: string;
  tuck_activities?: string;
}

interface ReviewerScore {
  reviewer: string;
  scores: Record<string, number>;
  notes: string;
}

interface InterviewFeedback {
  interviewer: string;
  role?: string;
  category_scores: Record<string, number>;
  endorsement?: number;
  strengths?: string;
  weaknesses?: string;
  comments: string;
  other_notes?: string;
}

interface ReviewerScoreExt extends ReviewerScore {
  endorsement?: string;
}

interface PeerReference {
  referee: string;
  feedback: string;
}

interface ResumeData {
  undergrad_school?: string;
  undergrad_location?: string;
  prior_companies?: string[];
  prior_titles?: string[];
  skills?: string[];
  nationality_hint?: string;
}

interface CandidateDetail extends CandidateListItem {
  email: string;
  international_status?: string;
  professional_experience: string;
  application_answers: ApplicationAnswers;
  application_review: ReviewerScore[];
  interview_feedback: InterviewFeedback[];
  peer_references: PeerReference[];
  skills: string[];
  resume_data?: ResumeData;
}

interface IntlGroup {
  count: number;
  names: string[];
}

interface TeamAnalysis {
  team_size: number;
  avg_work_experience?: number;
  impact_verticals: Record<string, number>;
  verticals_to_names?: Record<string, string[]>;
  background_distribution: Record<string, number>;
  bg_to_names?: Record<string, string[]>;
  gender_breakdown?: {
    female: IntlGroup;
    male: IntlGroup;
    unknown: IntlGroup;
  };
  international_breakdown?: {
    international: IntlGroup;
    domestic: IntlGroup;
    tbd: IntlGroup;
  };
  skills_distribution?: Record<string, number>;
  skills_to_names?: Record<string, string[]>;
  gaps: {
    backgrounds: string[];
  };
}

// ─── Constants ───────────────────────────────────────────────────────────────

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

const DECISION_COLORS: Record<string, { bg: string; text: string; ring: string }> = {
  Accept: { bg: "bg-emerald-500/20", text: "text-emerald-400", ring: "ring-emerald-500/30" },
  Discussion: { bg: "bg-amber-500/20", text: "text-amber-400", ring: "ring-amber-500/30" },
  Decline: { bg: "bg-red-500/20", text: "text-red-400", ring: "ring-red-500/30" },
  Pending: { bg: "bg-purple-500/20", text: "text-purple-400", ring: "ring-purple-500/30" },
  Withdrawal: { bg: "bg-gray-500/20", text: "text-gray-400", ring: "ring-gray-500/30" },
};

type FilterType = "All" | "Accept" | "Discussion" | "Decline" | "Pending";

// ─── Component ───────────────────────────────────────────────────────────────

export default function Home() {
  const [candidates, setCandidates] = useState<CandidateListItem[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [activeFilters, setActiveFilters] = useState<Set<string>>(new Set());
  const [teamAnalysis, setTeamAnalysis] = useState<TeamAnalysis | null>(null);
  const [activeCandidate, setActiveCandidate] = useState<CandidateDetail | null>(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [expandedSections, setExpandedSections] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);
  const [verticalPopover, setVerticalPopover] = useState<{ vertical: string; names: string[] } | null>(null);
  const [bgPopover, setBgPopover] = useState<{ vertical: string; names: string[] } | null>(null);
  const [skillsPopover, setSkillsPopover] = useState<{ vertical: string; names: string[] } | null>(null);
  const [intlPopover, setIntlPopover] = useState<{ label: string; names: string[] } | null>(null);

  // Fetch all candidates on mount
  useEffect(() => {
    fetch(`${API_BASE}/api/candidates`)
      .then((r) => r.json())
      .then((data: CandidateListItem[]) => {
        setCandidates(data);
        const acceptCodes = new Set(
          data.filter((c) => c.decision === "Accept").map((c) => c.code)
        );
        setSelected(acceptCodes);
        setLoading(false);
      })
      .catch((err) => {
        console.error("Failed to fetch candidates:", err);
        setLoading(false);
      });
  }, []);

  // Fetch team analysis whenever selection changes
  const fetchTeamAnalysis = useCallback(async (codes: Set<string>) => {
    if (codes.size === 0) {
      setTeamAnalysis(null);
      return;
    }
    try {
      const param = Array.from(codes).join(",");
      const res = await fetch(`${API_BASE}/api/team-analysis?selected=${param}`);
      const data: TeamAnalysis = await res.json();
      setTeamAnalysis(data);
    } catch (err) {
      console.error("Failed to fetch team analysis:", err);
    }
  }, []);

  useEffect(() => {
    fetchTeamAnalysis(selected);
  }, [selected, fetchTeamAnalysis]);

  // Toggle candidate selection
  const toggleCandidate = (code: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(code)) next.delete(code);
      else next.add(code);
      return next;
    });
  };

  // Open candidate profile
  const openProfile = async (code: string) => {
    setProfileLoading(true);
    setExpandedSections(new Set());
    try {
      const res = await fetch(`${API_BASE}/api/candidates/${code}`);
      const data: CandidateDetail = await res.json();
      setActiveCandidate(data);
    } catch (err) {
      console.error("Failed to fetch candidate:", err);
    }
    setProfileLoading(false);
  };

  const closeProfile = () => setActiveCandidate(null);

  const findCodeByName = (name: string) => {
    const c = candidates.find((c) => c.name === name);
    return c?.code;
  };

  const ClickableName = ({ name }: { name: string }) => {
    const code = findCodeByName(name);
    return code ? (
      <button
        onClick={() => openProfile(code)}
        className="text-xs bg-gray-700 text-blue-400 hover:text-blue-300 rounded px-2 py-0.5 cursor-pointer transition-colors"
      >
        {name}
      </button>
    ) : (
      <span className="text-xs bg-gray-700 text-gray-300 rounded px-2 py-0.5">{name}</span>
    );
  };

  const toggleSection = (key: string) => {
    setExpandedSections((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  // Filtered candidates
  const filtered =
    activeFilters.size === 0 ? candidates : candidates.filter((c) => activeFilters.has(c.decision));

  // ─── Render helpers ──────────────────────────────────────────────────────

  const DecisionBadge = ({ decision }: { decision: string }) => {
    const colors = DECISION_COLORS[decision] || DECISION_COLORS.Decline;
    return (
      <span
        className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${colors.bg} ${colors.text} ${colors.ring}`}
      >
        {decision}
      </span>
    );
  };

  const HorizontalBarWithPopover = ({
    data,
    maxVal,
    colorClass,
    namesMap,
    popover,
    setPopover,
  }: {
    data: Record<string, number>;
    maxVal?: number;
    colorClass?: string;
    namesMap?: Record<string, string[]>;
    popover: { vertical: string; names: string[] } | null;
    setPopover: (v: { vertical: string; names: string[] } | null) => void;
  }) => {
    const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
    const max = maxVal ?? Math.max(...entries.map(([, v]) => v), 1);
    return (
      <div className="space-y-2">
        {entries.map(([label, count]) => (
          <div key={label} className="flex items-center gap-3">
            <span className="w-28 text-xs text-gray-400 text-right truncate" title={label}>
              {label}
            </span>
            <div className="flex-1 h-5 bg-gray-800 rounded overflow-hidden">
              <div
                className={`h-full rounded ${colorClass || "bg-blue-500"} transition-all duration-300`}
                style={{ width: `${(count / max) * 100}%` }}
              />
            </div>
            {namesMap && namesMap[label] ? (
              <button
                onClick={() => setPopover(
                  popover?.vertical === label ? null : { vertical: label, names: namesMap[label] }
                )}
                className="w-6 text-xs text-blue-400 text-right hover:text-blue-300 cursor-pointer font-semibold"
                title="Click to see candidates"
              >
                {count}
              </button>
            ) : (
              <span className="w-6 text-xs text-gray-300 text-right">{count}</span>
            )}
          </div>
        ))}
        {popover && (
          <div className="mt-3 p-3 bg-gray-800 border border-gray-700 rounded-lg">
            <div className="flex items-center justify-between mb-2">
              <p className="text-xs font-semibold text-gray-300">{popover.vertical}</p>
              <button onClick={() => setPopover(null)} className="text-gray-500 hover:text-gray-300 text-xs">Close</button>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {popover.names.map((name, i) => (
                <ClickableName key={i} name={name} />
              ))}
            </div>
          </div>
        )}
      </div>
    );
  };

  // Decision update handler
  const updateDecision = async (code: string, newDecision: string) => {
    try {
      await fetch(`${API_BASE}/api/candidates/${code}/decision`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision: newDecision }),
      });
      setCandidates((prev) =>
        prev.map((c) => (c.code === code ? { ...c, decision: newDecision as CandidateListItem["decision"] } : c))
      );
      if (activeCandidate?.code === code) {
        setActiveCandidate((prev) => prev ? { ...prev, decision: newDecision as CandidateListItem["decision"] } : null);
      }
    } catch (err) {
      console.error("Failed to update decision:", err);
    }
  };

  // International status update handler
  const updateInternational = async (code: string, newStatus: string) => {
    try {
      await fetch(`${API_BASE}/api/candidates/${code}/international`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: newStatus }),
      });
      setCandidates((prev) =>
        prev.map((c) =>
          c.code === code ? { ...c, is_international: newStatus === "International" } : c
        )
      );
      if (activeCandidate?.code === code) {
        setActiveCandidate((prev) =>
          prev
            ? {
                ...prev,
                international_status: newStatus,
                is_international: newStatus === "International",
              }
            : null
        );
      }
      // Refresh team analysis to reflect change
      fetchTeamAnalysis(selected);
    } catch (err) {
      console.error("Failed to update international status:", err);
    }
  };

  // ─── Main layout ─────────────────────────────────────────────────────────

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-gray-950 text-gray-400">
        <div className="flex items-center gap-3">
          <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
            <circle
              className="opacity-25"
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              strokeWidth="4"
              fill="none"
            />
            <path
              className="opacity-75"
              fill="currentColor"
              d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
            />
          </svg>
          Loading candidates...
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      {/* Header */}
      <header className="border-b border-gray-800 bg-gray-950/80 backdrop-blur sticky top-0 z-30">
        <div className="max-w-[1600px] mx-auto px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white">
              TSVF Recruiting Dashboard
            </h1>
            <p className="text-sm text-gray-500 mt-0.5">Team Builder &amp; Candidate Review</p>
          </div>
          <div className="flex items-center gap-4 text-sm text-gray-400">
            <span>
              {candidates.length} candidates total
            </span>
            <button
              onClick={() => window.open(`${API_BASE}/api/export`, "_blank")}
              className="px-3 py-1.5 bg-gray-800 hover:bg-gray-700 text-gray-300 rounded-lg text-xs font-medium transition-colors"
            >
              Export CSV
            </button>
          </div>
        </div>
      </header>

      {/* Main content */}
      <div className="max-w-[1600px] mx-auto px-6 py-6 flex gap-6 flex-col lg:flex-row">
        {/* Left panel: Candidate list */}
        <div className="lg:w-[480px] flex-shrink-0">
          {/* Filter buttons */}
          <div className="flex gap-2 mb-4 flex-wrap">
            {(["Accept", "Discussion", "Pending", "Decline"] as const).map((f) => {
              const count = candidates.filter((c) => c.decision === f).length;
              const isActive = activeFilters.has(f);
              return (
                <button
                  key={f}
                  onClick={() => {
                    setActiveFilters((prev) => {
                      const next = new Set(prev);
                      if (next.has(f)) next.delete(f);
                      else next.add(f);
                      return next;
                    });
                  }}
                  className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? `${DECISION_COLORS[f]?.bg || "bg-gray-700"} ${DECISION_COLORS[f]?.text || "text-white"}`
                      : "bg-gray-900 text-gray-400 hover:bg-gray-800 hover:text-gray-300"
                  }`}
                >
                  {f}{" "}
                  <span className={isActive ? "opacity-70 ml-1" : "text-gray-500 ml-1"}>{count}</span>
                </button>
              );
            })}
          </div>

          {/* Candidate list */}
          <div className="space-y-1 max-h-[calc(100vh-200px)] overflow-y-auto pr-1">
            {filtered.map((c) => (
              <div
                key={c.code}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg border transition-colors ${
                  selected.has(c.code)
                    ? "border-blue-500/30 bg-blue-500/5"
                    : "border-gray-800 bg-gray-900/50 hover:bg-gray-900"
                }`}
              >
                {/* Checkbox */}
                <button
                  onClick={() => toggleCandidate(c.code)}
                  className={`w-5 h-5 rounded border-2 flex items-center justify-center flex-shrink-0 transition-colors ${
                    selected.has(c.code)
                      ? "bg-blue-600 border-blue-600"
                      : "border-gray-600 hover:border-gray-400"
                  }`}
                >
                  {selected.has(c.code) && (
                    <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                      <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                    </svg>
                  )}
                </button>

                {/* Candidate info */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => openProfile(c.code)}
                      className="text-sm font-medium text-gray-100 hover:text-blue-400 transition-colors truncate text-left"
                    >
                      {c.name}
                    </button>
                    <select
                      value={c.decision}
                      onChange={(e) => {
                        e.stopPropagation();
                        updateDecision(c.code, e.target.value);
                      }}
                      className={`text-[10px] font-medium rounded-full px-2 py-0.5 border-0 cursor-pointer ${
                        DECISION_COLORS[c.decision]?.bg || "bg-gray-700"
                      } ${DECISION_COLORS[c.decision]?.text || "text-gray-400"}`}
                    >
                      <option value="Accept">Accept</option>
                      <option value="Discussion">Discussion</option>
                      <option value="Pending">Pending</option>
                      <option value="Decline">Decline</option>
                    </select>
                    {c.is_international && (
                      <span className="text-[10px] text-sky-400 bg-sky-500/10 rounded-full px-1.5 py-0.5">
                        Intl
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5 mt-1 flex-wrap">
                    <span className="text-[10px] text-gray-500 bg-gray-800 rounded px-1.5 py-0.5">
                      {c.background_category}
                    </span>
                    {c.skills?.slice(0, 3).map((s) => (
                      <span key={s} className="text-[10px] text-gray-500 bg-gray-800 rounded px-1.5 py-0.5">
                        {s}
                      </span>
                    ))}
                    {(c.skills?.length || 0) > 3 && (
                      <span className="text-[10px] text-gray-500">+{c.skills.length - 3}</span>
                    )}
                  </div>
                </div>
              </div>
            ))}
            {filtered.length === 0 && (
              <p className="text-center text-gray-500 py-8">No candidates match this filter.</p>
            )}
          </div>
        </div>

        {/* Right panel: Team Composition Analysis */}
        <div className="flex-1 min-w-0 space-y-6">
          {/* Stat cards */}
          <div className="grid grid-cols-3 gap-4">
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
              <p className="text-xs text-gray-500 uppercase tracking-wider">Team Size</p>
              <p className="text-3xl font-bold text-white mt-1">{selected.size}</p>
            </div>
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
              <p className="text-xs text-gray-500 uppercase tracking-wider">Avg. Experience</p>
              <p className="text-3xl font-bold text-white mt-1">{teamAnalysis?.avg_work_experience ?? "-"}<span className="text-lg text-gray-500 ml-1">yrs</span></p>
            </div>
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-4">
              <p className="text-xs text-gray-500 uppercase tracking-wider">Candidates Pool</p>
              <p className="text-3xl font-bold text-white mt-1">{candidates.length}</p>
            </div>
          </div>

          {/* International & Gender Breakdown - side by side */}
          <div className="grid grid-cols-2 gap-4">
            {/* International */}
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">
                International
              </h3>
              {teamAnalysis?.international_breakdown ? (
                <>
                  <div className="flex gap-4">
                    {([
                      ["Intl", teamAnalysis.international_breakdown.international, "text-sky-400"],
                      ["Dom", teamAnalysis.international_breakdown.domestic, "text-gray-300"],
                      ["TBD", teamAnalysis.international_breakdown.tbd, "text-amber-400"],
                    ] as [string, IntlGroup, string][]).map(([label, group, color]) => (
                      <div key={label} className="flex items-baseline gap-1.5">
                        <span className="text-xs text-gray-500">{label}</span>
                        <button
                          onClick={() => setIntlPopover(
                            intlPopover?.label === label ? null : { label, names: group.names }
                          )}
                          className={`text-xl font-bold ${color} hover:opacity-80 cursor-pointer`}
                          title="Click to see names"
                        >
                          {group.count}
                        </button>
                      </div>
                    ))}
                  </div>
                  {intlPopover && !intlPopover.label.startsWith("gender-") && intlPopover.names.length > 0 && (
                    <div className="mt-3 p-2 bg-gray-800 border border-gray-700 rounded-lg">
                      <div className="flex items-center justify-between mb-1">
                        <p className="text-xs font-semibold text-sky-400">{intlPopover.label}</p>
                        <button onClick={() => setIntlPopover(null)} className="text-gray-500 hover:text-gray-300 text-[10px]">Close</button>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {intlPopover.names.map((name, i) => (
                          <ClickableName key={i} name={name} />
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <p className="text-gray-600 text-sm">Select candidates</p>
              )}
            </div>

            {/* Gender */}
            <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
              <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">
                Gender
              </h3>
              {teamAnalysis?.gender_breakdown ? (
                <>
                  <div className="flex gap-4">
                    {([
                      ["F", teamAnalysis.gender_breakdown.female, "text-pink-400"],
                      ["M", teamAnalysis.gender_breakdown.male, "text-blue-400"],
                      ["TBD", teamAnalysis.gender_breakdown.unknown, "text-amber-400"],
                    ] as [string, IntlGroup, string][]).map(([label, group, color]) => (
                      <div key={label} className="flex items-baseline gap-1.5">
                        <span className="text-xs text-gray-500">{label}</span>
                        <button
                          onClick={() => setIntlPopover(
                            intlPopover?.label === `gender-${label}` ? null : { label: `gender-${label}`, names: group.names }
                          )}
                          className={`text-xl font-bold ${color} hover:opacity-80 cursor-pointer`}
                          title="Click to see names"
                        >
                          {group.count}
                        </button>
                      </div>
                    ))}
                  </div>
                  {intlPopover && intlPopover.label.startsWith("gender-") && intlPopover.names.length > 0 && (
                    <div className="mt-3 p-2 bg-gray-800 border border-gray-700 rounded-lg">
                      <div className="flex items-center justify-between mb-1">
                        <p className="text-xs font-semibold text-pink-400">{intlPopover.label.replace("gender-", "")}</p>
                        <button onClick={() => setIntlPopover(null)} className="text-gray-500 hover:text-gray-300 text-[10px]">Close</button>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {intlPopover.names.map((name, i) => (
                          <ClickableName key={i} name={name} />
                        ))}
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <p className="text-gray-600 text-sm">Select candidates</p>
              )}
            </div>
          </div>

          {/* Background */}
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">
              Background
            </h3>
            {teamAnalysis && Object.keys(teamAnalysis.background_distribution).length > 0 ? (
              <HorizontalBarWithPopover data={teamAnalysis.background_distribution} colorClass="bg-blue-500" namesMap={teamAnalysis.bg_to_names} popover={bgPopover} setPopover={setBgPopover} />
            ) : (
              <p className="text-gray-600 text-sm">Select candidates to see distribution</p>
            )}
          </div>

          {/* Skill Set */}
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">
              Skill Set
            </h3>
            {teamAnalysis && teamAnalysis.skills_distribution && Object.keys(teamAnalysis.skills_distribution).length > 0 ? (
              <HorizontalBarWithPopover data={teamAnalysis.skills_distribution} colorClass="bg-purple-500" namesMap={teamAnalysis.skills_to_names} popover={skillsPopover} setPopover={setSkillsPopover} />
            ) : (
              <p className="text-gray-600 text-sm">Select candidates to see skills coverage</p>
            )}
          </div>

          {/* Impact Verticals */}
          <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
            <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-4">
              Impact Verticals Coverage
            </h3>
            {teamAnalysis && Object.keys(teamAnalysis.impact_verticals).length > 0 ? (
              <HorizontalBarWithPopover data={teamAnalysis.impact_verticals} colorClass="bg-emerald-500" namesMap={teamAnalysis.verticals_to_names} popover={verticalPopover} setPopover={setVerticalPopover} />
            ) : (
              <p className="text-gray-600 text-sm">Select candidates to see coverage</p>
            )}
          </div>

        </div>
      </div>

      {/* ─── Candidate Profile Modal ──────────────────────────────────────── */}
      {(activeCandidate || profileLoading) && (
        <div className="fixed inset-0 z-50 flex justify-end">
          {/* Backdrop */}
          <div
            className="absolute inset-0 bg-black/60 backdrop-blur-sm"
            onClick={closeProfile}
          />
          {/* Slide-over panel */}
          <div className="relative w-full max-w-2xl bg-gray-950 border-l border-gray-800 overflow-y-auto shadow-2xl">
            {profileLoading && !activeCandidate ? (
              <div className="flex items-center justify-center h-full text-gray-400">
                <svg className="animate-spin h-5 w-5 mr-2" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                Loading...
              </div>
            ) : activeCandidate ? (
              <div className="p-6 space-y-6">
                {/* Close button */}
                <button
                  onClick={closeProfile}
                  className="absolute top-4 right-4 text-gray-500 hover:text-gray-300 transition-colors"
                >
                  <svg className="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                  </svg>
                </button>

                {/* Header */}
                <div>
                  <div className="flex items-center gap-3">
                    <h2 className="text-2xl font-bold text-white">{activeCandidate.name}</h2>
                    <select
                      value={activeCandidate.decision}
                      onChange={(e) => updateDecision(activeCandidate.code, e.target.value)}
                      className={`text-xs font-medium rounded-full px-3 py-1 border-0 cursor-pointer ${
                        DECISION_COLORS[activeCandidate.decision]?.bg || "bg-gray-700"
                      } ${DECISION_COLORS[activeCandidate.decision]?.text || "text-gray-400"}`}
                    >
                      <option value="Accept">Accept</option>
                      <option value="Discussion">Discussion</option>
                      <option value="Pending">Pending</option>
                      <option value="Decline">Decline</option>
                    </select>
                    <select
                      value={activeCandidate.international_status || "Unknown"}
                      onChange={(e) => updateInternational(activeCandidate.code, e.target.value)}
                      className="text-xs font-medium rounded-full px-3 py-1 border-0 cursor-pointer bg-gray-700 text-gray-300"
                    >
                      <option value="International">International</option>
                      <option value="Domestic">Domestic</option>
                      <option value="Unknown">TBD</option>
                    </select>
                  </div>
                  <div className="flex items-center gap-3 mt-2 text-sm text-gray-400">
                    <span>{activeCandidate.email}</span>
                    <span className="text-gray-600">|</span>
                    <span className="font-mono text-gray-500">{activeCandidate.code}</span>
                  </div>
                </div>

                {/* Tags */}
                <div className="flex flex-wrap gap-2">
                  <span className="text-xs bg-gray-800 text-gray-300 rounded px-2 py-1">
                    {activeCandidate.background_category}
                  </span>
                  {activeCandidate.international_status === "International" && (
                    <span className="text-xs bg-sky-500/10 text-sky-400 rounded px-2 py-1">
                      International
                    </span>
                  )}
                  {activeCandidate.international_status === "Domestic" && (
                    <span className="text-xs bg-gray-700 text-gray-400 rounded px-2 py-1">
                      Domestic
                    </span>
                  )}
                  {activeCandidate.impact_verticals?.map((v) => (
                    <span
                      key={v}
                      className="text-xs bg-emerald-500/10 text-emerald-400 rounded px-2 py-1"
                    >
                      {v}
                    </span>
                  ))}
                  {activeCandidate.skills?.map((s) => (
                    <span
                      key={s}
                      className="text-xs bg-purple-500/10 text-purple-400 rounded px-2 py-1"
                    >
                      {s}
                    </span>
                  ))}
                </div>

                {/* Resume Background */}
                {activeCandidate.resume_data && (
                  <Section title="Resume Background">
                    <div className="grid grid-cols-2 gap-3 text-sm">
                      {activeCandidate.resume_data.undergrad_school && (
                        <div>
                          <p className="text-xs text-gray-500">Undergrad</p>
                          <p className="text-gray-300">{activeCandidate.resume_data.undergrad_school}</p>
                          {activeCandidate.resume_data.undergrad_location && (
                            <p className="text-xs text-gray-500">{activeCandidate.resume_data.undergrad_location}</p>
                          )}
                        </div>
                      )}
                      {activeCandidate.resume_data.nationality_hint && (
                        <div>
                          <p className="text-xs text-gray-500">Nationality</p>
                          <p className="text-gray-300">{activeCandidate.resume_data.nationality_hint}</p>
                        </div>
                      )}
                    </div>
                    {activeCandidate.resume_data.prior_companies && activeCandidate.resume_data.prior_companies.length > 0 && (
                      <div className="mt-3">
                        <p className="text-xs text-gray-500 mb-1">Prior Companies</p>
                        <div className="flex flex-wrap gap-1.5">
                          {activeCandidate.resume_data.prior_companies.map((co, i) => (
                            <span key={i} className="text-xs bg-gray-800 text-gray-300 rounded px-2 py-0.5">{co}</span>
                          ))}
                        </div>
                      </div>
                    )}
                    {activeCandidate.resume_data.prior_titles && activeCandidate.resume_data.prior_titles.length > 0 && (
                      <div className="mt-2">
                        <p className="text-xs text-gray-500 mb-1">Prior Roles</p>
                        <div className="flex flex-wrap gap-1.5">
                          {activeCandidate.resume_data.prior_titles.map((t, i) => (
                            <span key={i} className="text-xs bg-blue-500/10 text-blue-400 rounded px-2 py-0.5">{t}</span>
                          ))}
                        </div>
                      </div>
                    )}
                  </Section>
                )}

                {/* Professional Experience */}
                <Section title="Professional Experience">
                  <p className="text-sm text-gray-300 whitespace-pre-wrap leading-relaxed">
                    {activeCandidate.professional_experience || "No data available."}
                  </p>
                </Section>

                {/* Application Answers */}
                {activeCandidate.application_answers && (
                  <div className="space-y-1">
                    <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-2">
                      Application Answers
                    </h3>
                    {([
                      ["why_tsvf", "Why TSVF"],
                      ["early_stage_company", "Early Stage Company Pick"],
                      ["beyond_capital", "TSVF Additionality"],
                      ["tuck_activities", "Tuck Activities"],
                    ] as const).map(([key, label]) => {
                      const val = activeCandidate.application_answers[key];
                      if (!val) return null;
                      const expanded = expandedSections.has(key);
                      return (
                        <div key={key} className="border border-gray-800 rounded-lg overflow-hidden">
                          <button
                            onClick={() => toggleSection(key)}
                            className="w-full flex items-center justify-between px-4 py-2.5 text-left hover:bg-gray-900 transition-colors"
                          >
                            <span className="text-sm font-medium text-gray-300">{label}</span>
                            <svg
                              className={`w-4 h-4 text-gray-500 transition-transform ${expanded ? "rotate-180" : ""}`}
                              fill="none"
                              viewBox="0 0 24 24"
                              stroke="currentColor"
                              strokeWidth={2}
                            >
                              <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
                            </svg>
                          </button>
                          {expanded && (
                            <div className="px-4 py-3 border-t border-gray-800 bg-gray-900/50">
                              <p className="text-sm text-gray-400 whitespace-pre-wrap leading-relaxed">
                                {val}
                              </p>
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* Application Review */}
                {activeCandidate.application_review &&
                  activeCandidate.application_review.length > 0 && (
                    <Section title="Application Review">
                      <div className="space-y-4">
                        {activeCandidate.application_review.map((r, i) => {
                          const re = r as ReviewerScoreExt;
                          const endorseLabel = re.endorsement;
                          const endorseColor = endorseLabel === "Champion" ? "text-yellow-400 bg-yellow-500/10" : endorseLabel === "Support" ? "text-emerald-400 bg-emerald-500/10" : "text-gray-400 bg-gray-700";
                          return (
                          <div key={i} className="bg-gray-900/50 border border-gray-800 rounded-lg p-4">
                            <div className="flex items-center gap-2 mb-2">
                              <p className="text-sm font-medium text-gray-200">{r.reviewer}</p>
                              {endorseLabel && (
                                <span className={`text-xs rounded px-2 py-0.5 font-medium ${endorseColor}`}>{endorseLabel}</span>
                              )}
                            </div>
                            {r.scores && Object.keys(r.scores).length > 0 && (
                              <div className="flex flex-wrap gap-2 mb-2">
                                {Object.entries(r.scores).map(([k, v]) => (
                                  <span
                                    key={k}
                                    className="text-xs bg-gray-800 text-gray-300 rounded px-2 py-1"
                                  >
                                    {k}: <span className="font-semibold text-white">{v}</span>
                                  </span>
                                ))}
                              </div>
                            )}
                            {r.notes && (
                              <p className="text-sm text-gray-400 whitespace-pre-wrap">{r.notes}</p>
                            )}
                          </div>
                          );
                        })}
                      </div>
                    </Section>
                  )}

                {/* Interview Feedback */}
                {activeCandidate.interview_feedback &&
                  activeCandidate.interview_feedback.length > 0 && (
                    <Section title="Interview Feedback">
                      <div className="space-y-4">
                        {activeCandidate.interview_feedback.map((f, i) => {
                          const endorseNum = f.endorsement ?? 0;
                          const endorseLabel = endorseNum >= 5 ? "Champion" : endorseNum >= 4 ? "Support" : endorseNum >= 3 ? "Neutral" : endorseNum > 0 ? "Decline" : "";
                          const endorseColor = endorseLabel === "Champion" ? "text-yellow-400 bg-yellow-500/10" : endorseLabel === "Support" ? "text-emerald-400 bg-emerald-500/10" : endorseLabel === "Neutral" ? "text-gray-400 bg-gray-700" : endorseLabel === "Decline" ? "text-red-400 bg-red-500/10" : "";
                          return (
                          <div key={i} className="bg-gray-900/50 border border-gray-800 rounded-lg p-4">
                            <div className="flex items-center gap-2 mb-2">
                              <p className="text-sm font-medium text-gray-200">{f.interviewer}</p>
                              {f.role && <span className="text-xs text-gray-500">({f.role})</span>}
                              {endorseLabel && (
                                <span className={`text-xs rounded px-2 py-0.5 font-medium ${endorseColor}`}>{endorseLabel} ({endorseNum})</span>
                              )}
                            </div>
                            {f.category_scores && Object.keys(f.category_scores).length > 0 && (
                              <div className="flex flex-wrap gap-2 mb-2">
                                {Object.entries(f.category_scores).map(([k, v]) => (
                                  <span
                                    key={k}
                                    className="text-xs bg-gray-800 text-gray-300 rounded px-2 py-1"
                                  >
                                    {k}: <span className="font-semibold text-white">{v}</span>
                                  </span>
                                ))}
                              </div>
                            )}
                            {f.strengths && (
                              <p className="text-sm text-gray-400 mb-1"><span className="text-emerald-400 font-medium">Strengths:</span> {f.strengths}</p>
                            )}
                            {f.weaknesses && (
                              <p className="text-sm text-gray-400 mb-1"><span className="text-red-400 font-medium">Weaknesses:</span> {f.weaknesses}</p>
                            )}
                            {f.comments && (
                              <p className="text-sm text-gray-400 whitespace-pre-wrap">{f.comments}</p>
                            )}
                          </div>
                          );
                        })}
                      </div>
                    </Section>
                  )}

                {/* Peer References */}
                {activeCandidate.peer_references &&
                  activeCandidate.peer_references.length > 0 && (
                    <Section title="Peer References">
                      <div className="space-y-4">
                        {activeCandidate.peer_references.map((ref, i) => (
                          <div key={i} className="bg-gray-900/50 border border-gray-800 rounded-lg p-4">
                            <p className="text-sm font-medium text-gray-200 mb-2">{ref.referee}</p>
                            <p className="text-sm text-gray-400 whitespace-pre-wrap">
                              {ref.feedback}
                            </p>
                          </div>
                        ))}
                      </div>
                    </Section>
                  )}
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}

// ─── Section wrapper ─────────────────────────────────────────────────────────

function Section({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wider mb-3">
        {title}
      </h3>
      {children}
    </div>
  );
}
