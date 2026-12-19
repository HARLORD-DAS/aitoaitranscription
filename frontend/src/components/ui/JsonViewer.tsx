import React, { useState } from 'react';
import { Check, Copy } from 'lucide-react';

interface JsonViewerProps {
  data: unknown;
  title?: string;
  maxHeightClass?: string;
}

export const JsonViewer: React.FC<JsonViewerProps> = ({
  data,
  title,
  maxHeightClass = 'max-h-96',
}) => {
  const [copied, setCopied] = useState(false);
  const formatted = typeof data === 'string' ? data : JSON.stringify(data, null, 2);

  const handleCopy = async () => {
    await navigator.clipboard.writeText(formatted);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="border border-[#DCE5EF] rounded-lg bg-[#F8FAFD] overflow-hidden">
      <div className="flex items-center justify-between px-3 py-2 border-b border-[#DCE5EF] bg-white">
        <span className="text-xs font-medium text-[#62748A] uppercase tracking-wider">
          {title || 'Structured JSON Payload'}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#1769E0] hover:text-[#102A43] cursor-pointer"
        >
          {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
          {copied ? 'Copied' : 'Copy JSON'}
        </button>
      </div>
      <pre className={`p-3 text-xs font-mono text-[#172B4D] overflow-auto leading-relaxed ${maxHeightClass}`}>
        {formatted}
      </pre>
    </div>
  );
};
