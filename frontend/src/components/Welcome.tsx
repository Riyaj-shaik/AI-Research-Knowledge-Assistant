import { HeroArt } from './HeroArt'

const SUGGESTIONS = [
  'Summarise this in five points',
  'What are the most important names, dates and numbers?',
  'What should I read carefully?',
]

export function Welcome({ ready, onAsk }: { ready: boolean; onAsk: (question: string) => void }) {
  return (
    <div className="mx-auto grid max-w-5xl items-center gap-10 py-10 lg:min-h-full lg:grid-cols-[1.1fr_1fr] lg:py-6">
      <div className="animate-rise">
        <p className="text-5xl leading-[1.02] font-bold tracking-tight text-balance xl:text-6xl">
          Every answer shows its page.
        </p>
        <p className="mt-5 max-w-md text-lg text-muted">
          {ready
            ? 'Ask anything about your PDFs. Each answer is marked with the exact passage it came from.'
            : 'Drop a PDF anywhere on this screen, then ask it a question.'}
        </p>
        {ready && (
          <ul className="mt-7 flex flex-col items-start gap-2">
            {SUGGESTIONS.map((question) => (
              <li key={question}>
                <button
                  type="button"
                  onClick={() => onAsk(question)}
                  className="min-h-11 rounded-lg bg-linear-to-r from-marker to-marker bg-[length:0_100%] bg-no-repeat px-3 py-2 text-left font-semibold ring-1 ring-line transition-[background-size,color] duration-300 hover:bg-[length:100%_100%] hover:text-[#14151a]"
                >
                  {question}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="mx-auto w-full max-w-xs sm:max-w-sm lg:max-w-none">
        <HeroArt />
      </div>
    </div>
  )
}
