import React from 'react';
import { Sparkles, GraduationCap, Building2, Globe, Compass, BookOpen } from 'lucide-react';

const SUGGESTIONS = [
  {
    icon: BookOpen,
    label: "B.Sc Nursing 8-Semester Syllabus",
    prompt: "What is the syllabus of B.Sc Nursing for all semesters and how many semesters are there for B.Sc Nursing?"
  },
  {
    icon: Building2,
    label: "MMC Round 1 Vacancies",
    prompt: "How many vacant seats were available in Madras Medical College for B.Sc Nursing in Round 1?"
  },
  {
    icon: Compass,
    label: "Career Paths after GNM",
    prompt: "What career opportunities are available after GNM?"
  },
  {
    icon: GraduationCap,
    label: "B.Sc Nursing Eligibility & Age",
    prompt: "What is the minimum age requirement for B.Sc Nursing admission in Tamil Nadu?"
  },
  {
    icon: Globe,
    label: "UK NMC Registration & Tests",
    prompt: "How can Indian nurses register with the UK NMC and what English tests are accepted?"
  },
  {
    icon: Sparkles,
    label: "Higher Education (M.Sc / Ph.D)",
    prompt: "What higher study options are available for nurses?"
  }
];

export default function SuggestionChips({ onSelect, disabled = false }) {
  return (
    <div className="suggestion-chips-wrapper my-6">
      <div className="text-center mb-4">
        <h3 className="text-sm font-semibold text-slate-700 flex items-center justify-center gap-1.5">
          <Sparkles className="w-4 h-4 text-teal-600" />
          <span>Recommended Student & Career Inquiries</span>
        </h3>
        <p className="text-xs text-slate-500 mt-1">
          Click any prompt to submit directly to the grounded knowledge base
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 max-w-3xl mx-auto">
        {SUGGESTIONS.map((item, index) => {
          const Icon = item.icon;
          return (
            <button
              key={index}
              onClick={() => onSelect(item.prompt)}
              disabled={disabled}
              className="suggestion-chip flex items-center gap-2.5 p-3 rounded-xl text-left bg-white border border-slate-200/90 hover:border-teal-500 hover:shadow-sm hover:bg-teal-50/30 transition-all text-xs font-medium text-slate-700 disabled:opacity-50 disabled:cursor-not-allowed group"
            >
              <div className="w-7 h-7 rounded-lg bg-teal-50 border border-teal-100 flex items-center justify-center text-teal-700 group-hover:bg-teal-600 group-hover:text-white transition-colors flex-shrink-0">
                <Icon className="w-3.5 h-3.5" />
              </div>
              <span className="truncate group-hover:text-teal-900">{item.label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

