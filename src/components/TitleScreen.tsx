import React, { useRef, useState } from 'react';
import { Upload, Play } from 'lucide-react';
import { buildGeminiDungeon } from '../game/geminiDungeon';
import { validatePdfFileSelection } from '../game/pdfQuestionEngine';
import { DungeonDataset } from '../game/types';

interface TitleScreenProps {
  dataset: DungeonDataset;
  onDatasetLoaded: (dataset: DungeonDataset) => void;
  onStartGame: () => void;
}

export const TitleScreen: React.FC<TitleScreenProps> = ({
  dataset,
  onDatasetLoaded,
  onStartGame,
}) => {
  const pdfInputRef = useRef<HTMLInputElement | null>(null);
  const [pdfStatus, setPdfStatus] = useState<string>('');
  const [pdfError, setPdfError] = useState<string>('');
  const [loadingPdf, setLoadingPdf] = useState(false);

  const handlePdfChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;

    const validationError = validatePdfFileSelection(file);
    if (validationError) {
      setPdfError(validationError);
      setPdfStatus('');
      return;
    }

    setLoadingPdf(true);
    setPdfError('');
    setPdfStatus('Generating and checking questions with Gemini...');
    const seed = Math.floor(Math.random() * 90000) + 100;

    try {
      const response = await fetch('/api/pdf-questions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/pdf' },
        body: file,
        signal: AbortSignal.timeout(190_000),
      });
      const result = await response.json().catch(() => null);
      if (!response.ok || !result) {
        throw new Error(typeof result?.error === 'string' ? result.error : 'The Gemini question server is unavailable.');
      }

      const nextDataset = buildGeminiDungeon(result, file.name, seed);
      onDatasetLoaded(nextDataset);
      setPdfStatus(`Ready: ${file.name} (${nextDataset.questions.length} rooms forged)`);
    } catch (err) {
      setPdfStatus('');
      setPdfError(err instanceof Error ? err.message : 'Unable to generate questions for this PDF.');
    } finally {
      setLoadingPdf(false);
    }
  };

  return (
    <div className="pointer-events-none fixed inset-0 z-20 flex flex-col items-center justify-between px-6 py-8">
      {/* Top Safe Margin Spacer */}
      <div className="h-4" />

      {/* Centered FNF Title Card over Purple Stage */}
      <main className="pointer-events-auto flex w-full max-w-xl flex-col items-center gap-5">
        <div className="animate-fnf-bounce flex flex-col items-center">
          <svg
            viewBox="0 0 540 120"
            className="h-24 w-full max-w-[460px] drop-shadow-[0_8px_0_#090514]"
            aria-label="KnowBound"
          >
            <text
              x="270"
              y="88"
              textAnchor="middle"
              fontFamily="Fredoka, Nunito, sans-serif"
              fontWeight="700"
              fontSize="78"
              fill="#fde047"
              stroke="#090514"
              strokeWidth="16"
              paintOrder="stroke fill"
              letterSpacing="3"
            >
              KNOWBOUND
            </text>
          </svg>
          <p className="fnf-outline-sm -mt-2 text-center font-cartoon text-lg font-bold tracking-wide text-[#fde047]">
            Beat the Dungeon. Master Your Study Guide.
          </p>
        </div>

        <section className="fnf-box flex w-full flex-col gap-4 bg-[#4c1d95]/95 p-6">
          <div className="flex flex-col gap-1 text-center">
            <span className="text-xs font-extrabold uppercase tracking-wider text-[#facc15]/85">
              Active Study Deck
            </span>
            <p className="fnf-outline-sm truncate font-cartoon text-lg font-bold text-[#fde047]">
              {dataset.filename}
            </p>
          </div>

          <button
            type="button"
            data-start="true"
            onClick={onStartGame}
            className="fnf-btn menu-action menu-action-primary"
          >
            <Play className="h-7 w-7 fill-[#090514]" />
            <span>Play</span>
          </button>

          <button
            type="button"
            onClick={() => pdfInputRef.current?.click()}
            disabled={loadingPdf}
            className="fnf-btn menu-action menu-action-secondary"
          >
            <Upload className="h-5 w-5 shrink-0" />
            <span className="truncate">{loadingPdf ? 'Generating Questions...' : 'Upload Study PDF'}</span>
          </button>

          <input
            ref={pdfInputRef}
            type="file"
            data-testid="pdf-file-input"
            accept=".pdf,application/pdf"
            className="hidden"
            onChange={handlePdfChange}
          />

          {pdfStatus && (
            <p role="status" className="text-center text-sm font-extrabold text-[#4ade80]">
              {pdfStatus}
            </p>
          )}
          {pdfError && (
            <p
              role="alert"
              className="rounded-lg border-[3px] border-[#090514] bg-[#991b1b] px-3 py-2 text-center text-sm font-extrabold text-[#fde047]"
            >
              {pdfError}
            </p>
          )}
        </section>
      </main>

      {/* Bottom Safe Margin Control Hint */}
      <p className="fnf-outline-sm text-center font-cartoon text-sm font-bold tracking-wide text-[#fde047]">
        WASD Move · Left Click Attack / Shoot · Space Dash · Q Ability · E Interact · P Pause
      </p>
    </div>
  );
};
