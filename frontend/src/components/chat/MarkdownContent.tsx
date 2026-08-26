import React from 'react';

interface MarkdownContentProps {
  content: string;
}

export const MarkdownContent: React.FC<MarkdownContentProps> = ({ content }) => {
  // Simple, safe parser for assistant response markdown
  const renderFormattedText = (text: string) => {
    // Split lines into blocks
    const lines = text.split('\n');
    const elements: React.ReactNode[] = [];
    let inCodeBlock = false;
    let codeBlockContent: string[] = [];
    let codeBlockLang = '';
    let listItems: string[] = [];
    let listType: 'ul' | 'ol' = 'ul';

    const flushList = () => {
      if (listItems.length > 0) {
        if (listType === 'ul') {
          elements.push(
            <ul key={`ul-${elements.length}`} style={{ margin: '0.4rem 0 0.6rem 1.25rem', paddingLeft: '0.5rem' }}>
              {listItems.map((item, idx) => (
                <li key={idx} style={{ marginBottom: '0.25rem', lineHeight: 1.5 }}>
                  {parseInlineFormatting(item)}
                </li>
              ))}
            </ul>
          );
        } else {
          elements.push(
            <ol key={`ol-${elements.length}`} style={{ margin: '0.4rem 0 0.6rem 1.25rem', paddingLeft: '0.5rem' }}>
              {listItems.map((item, idx) => (
                <li key={idx} style={{ marginBottom: '0.25rem', lineHeight: 1.5 }}>
                  {parseInlineFormatting(item)}
                </li>
              ))}
            </ol>
          );
        }
        listItems = [];
      }
    };

    const parseInlineFormatting = (lineText: string): React.ReactNode => {
      // Inline code, bold, italic
      const parts: React.ReactNode[] = [];
      let remaining = lineText;
      let key = 0;

      while (remaining.length > 0) {
        // Check for inline code `...`
        const codeMatch = remaining.match(/^`([^`]+)`/);
        if (codeMatch) {
          parts.push(
            <code
              key={key++}
              style={{
                backgroundColor: 'var(--bg-surface)',
                color: 'var(--color-primary-400)',
                padding: '0.15rem 0.35rem',
                borderRadius: 'var(--radius-sm)',
                fontSize: '0.85em',
                fontFamily: 'var(--font-mono)',
                border: '1px solid var(--border-color)',
              }}
            >
              {codeMatch[1]}
            </code>
          );
          remaining = remaining.slice(codeMatch[0].length);
          continue;
        }

        // Check for bold **...**
        const boldMatch = remaining.match(/^\*\*([^*]+)\*\*/);
        if (boldMatch) {
          parts.push(
            <strong key={key++} style={{ fontWeight: 700, color: 'var(--text-primary)' }}>
              {boldMatch[1]}
            </strong>
          );
          remaining = remaining.slice(boldMatch[0].length);
          continue;
        }

        // Check for italic *...*
        const italicMatch = remaining.match(/^\*([^*]+)\*/);
        if (italicMatch) {
          parts.push(<em key={key++}>{italicMatch[1]}</em>);
          remaining = remaining.slice(italicMatch[0].length);
          continue;
        }

        // Plain text until next token
        const nextSpecial = remaining.search(/[`*]/);
        if (nextSpecial === -1) {
          parts.push(remaining);
          break;
        } else if (nextSpecial === 0) {
          // Token didn't match fully (e.g. single * without pair)
          parts.push(remaining[0]);
          remaining = remaining.slice(1);
        } else {
          parts.push(remaining.slice(0, nextSpecial));
          remaining = remaining.slice(nextSpecial);
        }
      }

      return parts;
    };

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];

      // Code block delimiters ```
      if (line.trim().startsWith('```')) {
        if (inCodeBlock) {
          elements.push(
            <pre
              key={`code-${elements.length}`}
              style={{
                backgroundColor: 'var(--bg-app)',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-md)',
                padding: 'var(--space-4)',
                overflowX: 'auto',
                fontSize: '0.875rem',
                margin: '0.5rem 0',
              }}
            >
              <code className={codeBlockLang ? `language-${codeBlockLang}` : undefined}>
                {codeBlockContent.join('\n')}
              </code>
            </pre>
          );
          inCodeBlock = false;
          codeBlockContent = [];
          codeBlockLang = '';
        } else {
          flushList();
          inCodeBlock = true;
          codeBlockLang = line.trim().slice(3).trim();
        }
        continue;
      }

      if (inCodeBlock) {
        codeBlockContent.push(line);
        continue;
      }

      // Headers #, ##, ###
      if (line.startsWith('### ')) {
        flushList();
        elements.push(
          <h4 key={`h4-${elements.length}`} style={{ margin: '0.75rem 0 0.35rem 0', fontSize: '1rem', fontWeight: 700 }}>
            {parseInlineFormatting(line.slice(4))}
          </h4>
        );
        continue;
      }
      if (line.startsWith('## ')) {
        flushList();
        elements.push(
          <h3 key={`h3-${elements.length}`} style={{ margin: '0.85rem 0 0.4rem 0', fontSize: '1.1rem', fontWeight: 700 }}>
            {parseInlineFormatting(line.slice(3))}
          </h3>
        );
        continue;
      }
      if (line.startsWith('# ')) {
        flushList();
        elements.push(
          <h2 key={`h2-${elements.length}`} style={{ margin: '1rem 0 0.5rem 0', fontSize: '1.25rem', fontWeight: 700 }}>
            {parseInlineFormatting(line.slice(2))}
          </h2>
        );
        continue;
      }

      // Unordered List - or *
      const ulMatch = line.match(/^[\*\-]\s+(.+)/);
      if (ulMatch) {
        if (listType !== 'ul') flushList();
        listType = 'ul';
        listItems.push(ulMatch[1]);
        continue;
      }

      // Ordered List 1.
      const olMatch = line.match(/^\d+\.\s+(.+)/);
      if (olMatch) {
        if (listType !== 'ol') flushList();
        listType = 'ol';
        listItems.push(olMatch[1]);
        continue;
      }

      // Empty line
      if (!line.trim()) {
        flushList();
        elements.push(<div key={`spacer-${elements.length}`} style={{ height: '0.4rem' }} />);
        continue;
      }

      // Regular Paragraph
      flushList();
      elements.push(
        <p key={`p-${elements.length}`} style={{ margin: '0.35rem 0', lineHeight: 1.6, color: 'var(--text-primary)' }}>
          {parseInlineFormatting(line)}
        </p>
      );
    }

    flushList();
    return elements;
  };

  return <div className="markdown-content">{renderFormattedText(content)}</div>;
};
