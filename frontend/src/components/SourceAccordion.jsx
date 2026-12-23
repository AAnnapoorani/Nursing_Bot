import React, { useState } from 'react';
import { 
  ChevronDown, 
  ChevronUp, 
  FileText, 
  CheckCircle2, 
  ShieldCheck, 
  Globe, 
  ExternalLink, 
  Calendar 
} from 'lucide-react';

/**
 * Derive human-friendly badge info from internal source filenames.
 */
function getSourceBadge(sourceName = '') {
  const s = sourceName.toLowerCase();
  if (s.includes('vacancy') || s.includes('allotment')) {
    return { label: 'Seat Matrix & Cutoffs', color: 'bg-amber-500/10 text-amber-700 border-amber-300' };
  }
  if (s.includes('international') || s.includes('uk') || s.includes('noc')) {
    return { label: 'International Pathway', color: 'bg-purple-500/10 text-purple-700 border-purple-300' };
  }
  if (s.includes('tamil_nadu') || s.includes('tn_') || s.includes('tnnmc')) {
    return { label: 'Tamil Nadu Official', color: 'bg-emerald-500/10 text-emerald-700 border-emerald-300' };
  }
  if (s.includes('regulation') || s.includes('curriculum')) {
    return { label: 'INC Regulations', color: 'bg-blue-500/10 text-blue-700 border-blue-300' };
  }
  if (s.includes('india_')) {
    return { label: 'National Career Data', color: 'bg-sky-500/10 text-sky-700 border-sky-300' };
  }
  return { label: 'Verified Document', color: 'bg-slate-500/10 text-slate-700 border-slate-300' };
}

/**
 * Validate that a URL is safe to open in a new tab.
 */
function isSafeWebUrl(url) {
  if (!url || typeof url !== 'string') return false;
  const clean = url.trim().toLowerCase();
  return clean.startsWith('http://') || clean.startsWith('https://');
}

export default function SourceAccordion({ sources = [], sourceDetails = [] }) {
  const [isOpen, setIsOpen] = useState(false);

  // Use rich sourceDetails if available, otherwise synthesize from sources string array
  const items = (sourceDetails && sourceDetails.length > 0)
    ? sourceDetails
    : (sources || []).map((src) => {
        const isWeb = typeof src === 'string' && src.startsWith('[Web]');
        return {
          title: src,
          url: null,
          publication_date: null,
          source_type: isWeb ? 'web' : 'internal',
          domain: isWeb ? src.replace('[Web]', '').trim() : 'internal_knowledge_base',
          is_official: false,
          file_name: isWeb ? null : src
        };
      });

  if (!items || items.length === 0) return null;

  const webCount = items.filter((i) => i.source_type === 'web').length;
  const internalCount = items.filter((i) => i.source_type === 'internal').length;

  return (
    <div className="source-accordion-container mt-3 pt-3 border-t border-slate-200/80">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="source-accordion-toggle flex items-center justify-between w-full text-left text-xs font-medium text-slate-600 hover:text-teal-700 transition-colors py-1 px-2 rounded hover:bg-slate-50"
        aria-expanded={isOpen}
      >
        <div className="flex items-center gap-1.5">
          <ShieldCheck className="w-4 h-4 text-teal-600" />
          <span>
            Verified Sources ({items.length} total
            {webCount > 0 ? ` • ${webCount} live web` : ''}
            {internalCount > 0 ? ` • ${internalCount} knowledge base` : ''})
          </span>
        </div>
        <div className="flex items-center gap-1 text-slate-400">
          <span className="text-[11px]">{isOpen ? 'Hide citations' : 'Show citations'}</span>
          {isOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </div>
      </button>

      {isOpen && (
        <div className="source-list-content mt-2 space-y-2 pl-1 animate-fadeIn">
          {items.map((item, idx) => {
            const isWeb = item.source_type === 'web';
            const safeUrl = isSafeWebUrl(item.url) ? item.url : null;
            const badge = !isWeb ? getSourceBadge(item.file_name || item.title) : null;

            if (isWeb) {
              return (
                <div
                  key={idx}
                  className="source-card p-2.5 rounded-lg bg-sky-50/60 border border-sky-200 text-xs text-slate-800 gap-2 flex flex-col sm:flex-row sm:items-center justify-between transition-all hover:bg-sky-50"
                >
                  <div className="flex items-start sm:items-center gap-2 min-w-0">
                    <Globe className="w-4 h-4 text-sky-600 flex-shrink-0 mt-0.5 sm:mt-0" />
                    <div className="min-w-0">
                      {safeUrl ? (
                        <a
                          href={safeUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="font-medium text-sky-800 hover:text-sky-950 hover:underline flex items-center gap-1 truncate"
                          title={item.title}
                        >
                          <span className="truncate">{item.title}</span>
                          <ExternalLink className="w-3 h-3 text-sky-500 flex-shrink-0" />
                        </a>
                      ) : (
                        <span className="font-medium text-slate-800 truncate" title={item.title}>
                          {item.title}
                        </span>
                      )}
                      <div className="flex items-center gap-2 text-[10px] text-slate-500 mt-0.5">
                        <span className="font-mono">{item.domain || 'Official Web'}</span>
                        {item.publication_date && (
                          <span className="flex items-center gap-0.5 text-slate-600">
                            <Calendar className="w-2.5 h-2.5" /> {item.publication_date}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 flex-shrink-0 mt-1 sm:mt-0">
                    {item.is_official ? (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-emerald-100 text-emerald-800 border border-emerald-300 flex items-center gap-1">
                        <CheckCircle2 className="w-3 h-3 text-emerald-600" /> Official Portal
                      </span>
                    ) : (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-sky-100 text-sky-800 border border-sky-300">
                        Live Web
                      </span>
                    )}
                  </div>
                </div>
              );
            }

            // Internal Knowledge Base Card
            return (
              <div
                key={idx}
                className="source-card flex flex-col sm:flex-row sm:items-center justify-between p-2 rounded-lg bg-slate-50/90 border border-slate-200 text-xs text-slate-700 gap-1.5"
              >
                <div className="flex items-center gap-2 truncate">
                  <FileText className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
                  <span className="font-mono text-[11px] text-slate-800 truncate" title={item.file_name || item.title}>
                    {item.file_name || item.title}
                  </span>
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-medium border ${badge.color}`}>
                    {badge.label}
                  </span>
                  <span className="flex items-center gap-1 text-[10px] text-emerald-600 font-medium">
                    <CheckCircle2 className="w-3 h-3" /> Grounded
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
