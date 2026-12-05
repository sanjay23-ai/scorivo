import type { Metadata } from "next";
import Link from "next/link";

import { Section } from "@/components/Section";
import { api } from "@/lib/api";
import { kickoffTime, shortDate } from "@/lib/format";

export const metadata: Metadata = { title: "Model card" };

const TH = "py-5 pr-8 font-normal";
const TD = "py-5 pr-8 text-right";

export default async function AboutPage() {
  const [card, health] = await Promise.all([api.model(), api.health()]);
  const m = card.metrics.markets;
  const halfLifeDays = Math.round(Math.log(2) / card.params.xi);
  const shotsShare = Math.round((card.params.sot_weight ?? 0) * 100);
  const calibrated = (card.params.calibration?.n ?? 0) > 0;
  const leagues = Object.entries(card.metrics.leagues);
  const refresh = health.jobs.refresh;
  const sched = health.scheduler;

  return (
    <>
      <header className="flex flex-col gap-5">
        <h1 className="text-4xl font-semibold">Model card</h1>
        <p className="max-w-prose text-text-tertiary">
          How the predictions are made, what they are trained on, how well they do, and where they fall short.
        </p>
        <p className="text-sm text-text-tertiary">
          Production model <strong className="font-semibold text-text-primary">{card.model_version}</strong>, trained{" "}
          {shortDate(card.trained_at)}. Data last refreshed{" "}
          {refresh?.finished_at ? `${shortDate(refresh.finished_at)} ${kickoffTime(refresh.finished_at)} UK` : "–"}
          {health.status === "ok" ? "." : " (the last pipeline run had a problem; the next one retries it)."}
        </p>
      </header>

      <Section id="how" title="How it works">
        <ol className="flex max-w-prose list-decimal flex-col gap-5 pl-10">
          <li>For each team the model estimates an attacking and a defensive strength, plus a home advantage, from past matches
            in its own league.{" "}
            {shotsShare > 0
              ? `It counts ${100 - shotsShare}% goals and ${shotsShare}% shots on target (converted to goals at the league's own rate), because shots are a steadier sign of strength than goals. `
              : ""}
            Recent matches count more: a result loses half its weight every {halfLifeDays} days.</li>
          <li>It does this separately for the first and second half, because goals are not spread evenly across a match.</li>
          <li>Those strengths give expected goals for each side in each half. A Dixon-Coles correction adjusts the chances of
            0-0, 1-0, 0-1 and 1-1, which a plain Poisson model gets wrong.</li>
          <li>The two half grids combine into one full-time scoreline grid. Every market (result, total goals, both teams to
            score, half goals) is summed from it, so the numbers can never contradict each other.</li>
          <li>Newly promoted teams start from a below-average prior until their own results build up.</li>
          {calibrated && (
            <li>A last step corrects the match-result chances with each team&apos;s Elo rating, which remembers more than
              the goals model&apos;s three years, and tones down the goals model&apos;s slight overconfidence. It is learned
              only from earlier predictions, and the scoreline grid is rescaled to match it, so the markets still agree.</li>
          )}
        </ol>
      </Section>

      <Section id="schedule" title="How the site keeps itself up to date">
        <ul className="flex max-w-prose list-disc flex-col gap-3 pl-10">
          <li>Every {sched.refresh_every_hours} hours the server downloads new results, fixtures and prices, checks them, and
            publishes fresh predictions for every upcoming match.</li>
          <li>Every {sched.retrain_every_days} days it re-runs the full backtest and refreshes the track record.</li>
          <li>A prediction is fixed once its match kicks off. Matches with no prediction before kick-off stay blank; we never
            fill one in afterwards.</li>
          <li>If a run fails, the site keeps showing the last good predictions and retries 30 minutes later.</li>
          <li>Live scores, full-time scores on the night and postponed or abandoned matches come from ESPN, checked every
            minute while matches are on. They are for display: the track record and accas only count a result once
            football-data.co.uk publishes it, usually within two days.</li>
        </ul>
      </Section>

      <Section id="data" title="Training data">
        <ul className="flex max-w-prose list-disc flex-col gap-3 pl-10">
          <li>Results with half-time scores for {leagues.length} leagues from football-data.co.uk: {card.train_seasons}.</li>
          <li>Kick-off times and rounds from fixturedownload.com where it has the league; other leagues show matches once
            they are listed, usually a few days ahead.</li>
          <li>Bookmaker prices are only a benchmark. They never go into the model, so the comparison stays fair.</li>
          <li>Settings were tuned on the two seasons before each league&apos;s scored seasons (Premier League
            2017/18–2019/20), then frozen for every season scored after.{" "}
            <a className="underline underline-offset-4 hover:text-text-accent"
               href="https://github.com/sanjay23-ai/scorivo/blob/main/pipeline/research/README.md">Research notes</a>.</li>
        </ul>
      </Section>

      <Section id="leagues" title="Backtest by league"
               intro="Walk-forward: train on everything before a week, predict that week, move on. Match result (1X2) log loss; lower is better.">
        <div className="overflow-x-auto">
          <table className="tabular w-full min-w-[560px] text-left text-sm">
            <caption className="sr-only">Match result log loss by league, model versus bookmaker</caption>
            <thead className="text-xs text-text-tertiary">
              <tr className="border-b border-border-subtle">
                <th scope="col" className={TH}>League</th>
                <th scope="col" className={`${TH} text-right`}>Matches</th>
                <th scope="col" className={`${TH} text-right`}>Model</th>
                <th scope="col" className={`${TH} text-right`}>Bookmaker</th>
                <th scope="col" className="py-5 text-right font-normal">Gap</th>
              </tr>
            </thead>
            <tbody>
              {leagues.map(([code, l]) => {
                const r = l["1x2"];
                const gap = r?.bookmaker ? r.model.log_loss - r.bookmaker.log_loss : null;
                return (
                  <tr key={code} className="border-b border-border-subtle last:border-0">
                    <th scope="row" className={TH}>
                      <Link href={`/track-record?league=${code}`} className="underline-offset-4 hover:underline">{l.name}</Link>
                      <span className="text-text-tertiary"> · {l.country}</span>
                    </th>
                    <td className={TD}>{r ? r.model.n.toLocaleString("en-GB") : "–"}</td>
                    <td className={`${TD} font-semibold`}>{r ? r.model.log_loss.toFixed(3) : "–"}</td>
                    <td className={`${TD} text-text-tertiary`}>{r?.bookmaker?.log_loss.toFixed(3) ?? "–"}</td>
                    <td className="py-5 text-right">{gap != null ? `${gap > 0 ? "+" : "−"}${Math.abs(gap).toFixed(3)}` : "–"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="max-w-prose text-sm text-text-tertiary">
          All leagues: model {m["1x2"].model.log_loss.toFixed(3)} v bookmaker {m["1x2"].bookmaker?.log_loss.toFixed(3)} on match
          result; {m.ou25.model.log_loss.toFixed(3)} v {m.ou25.bookmaker?.log_loss.toFixed(3)} on over/under 2.5. A positive gap
          means the bookmaker was more accurate.
        </p>
      </Section>

      {card.metrics.per_season_1x2?.length > 0 && (
        <Section id="epl" title="Premier League by season" intro="The longest backtest we run, from 2020/21.">
          <div className="overflow-x-auto">
            <table className="tabular w-full min-w-[480px] text-left text-sm">
              <caption className="sr-only">Premier League match result log loss by season</caption>
              <thead className="text-xs text-text-tertiary">
                <tr className="border-b border-border-subtle">
                  <th scope="col" className={TH}>Season</th>
                  <th scope="col" className={`${TH} text-right`}>Matches</th>
                  <th scope="col" className={`${TH} text-right`}>Model</th>
                  <th scope="col" className={`${TH} text-right`}>Bookmaker</th>
                  <th scope="col" className="py-5 text-right font-normal">Gap</th>
                </tr>
              </thead>
              <tbody>
                {card.metrics.per_season_1x2.map((s) => {
                  const gap = s.bookmaker_log_loss != null ? s.model_log_loss - s.bookmaker_log_loss : null;
                  return (
                    <tr key={s.season} className="border-b border-border-subtle last:border-0">
                      <th scope="row" className={TH}>{s.season}</th>
                      <td className={TD}>{s.n}</td>
                      <td className={`${TD} font-semibold`}>{s.model_log_loss.toFixed(3)}</td>
                      <td className={`${TD} text-text-tertiary`}>{s.bookmaker_log_loss?.toFixed(3) ?? "–"}</td>
                      <td className="py-5 text-right">{gap != null ? `${gap > 0 ? "+" : "−"}${Math.abs(gap).toFixed(3)}` : "–"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {card.metrics.ft_direct_1x2_log_loss != null && (
            <p className="max-w-prose text-sm text-text-tertiary">
              Fitting full-time goals directly instead of halves scores {card.metrics.ft_direct_1x2_log_loss.toFixed(3)} here,
              so the half-by-half model stays.
            </p>
          )}
        </Section>
      )}

      <Section id="limits" title="Limitations">
        <ul className="flex max-w-prose list-disc flex-col gap-3 pl-10">
          <li>The bookmaker is still more accurate on match results in every league. This baseline is the bar the next models
            (gradient boosting on xG and form, stacked with this one) must beat before they replace it.</li>
          <li>No team news yet: injuries, suspensions and rotation are invisible to the model until they show up in results.</li>
          <li>Each league is modelled on its own, so cup and European matches are not covered.</li>
          <li>Football is low scoring and noisy. Even a well-calibrated 70% favourite fails to win three times in ten.</li>
          <li>Pre-match only: no in-play predictions.</li>
        </ul>
      </Section>

      <Section id="acca" title="Acca builder">
        <ul className="flex max-w-prose list-disc flex-col gap-3 pl-10">
          <li>The <Link href="/acca" className="underline underline-offset-4 hover:text-text-accent">acca builder</Link>{" "}
            searches every combination of a day&apos;s matches (one leg per match) for the one most likely to land at your
            target odds, or stacks the surest legs.</li>
          <li>A leg&apos;s chance is our model&apos;s probability averaged with the bookmaker&apos;s, where the bookmaker has
            priced that market. On its own the model overrated the legs it picked: in the daily backtest its &ldquo;most
            likely&rdquo; accas were expected to land 32% of the time and landed 24%. The average expected 30% and landed 30%.</li>
          <li>At target odds of 10 Scorivo is still too optimistic (about 11% expected, 7% landed), and every setting we
            tested lost money, by 15% to 36% of stakes (backtest from 2023/24 to December 2026). The builder shows the latest
            version of this check under every acca.</li>
          <li>Legs without a bookmaker price get an estimated price: the fair price less the average margin in our data.</li>
        </ul>
      </Section>

      <Section id="responsible" title="Responsible use">
        <p className="max-w-prose">
          Scorivo is for information and entertainment, not advice. It doesn&apos;t take bets, link to bookmakers or earn
          from them. If you bet, set a limit first, only stake what you can afford to lose, and never chase losses. You
          must be 18 or over to gamble in the UK. Free, confidential help is at{" "}
          <a href="https://www.begambleaware.org" rel="noopener noreferrer" target="_blank"
             className="underline underline-offset-4 hover:text-text-accent">
            BeGambleAware.org<span className="sr-only"> (opens in a new tab)</span>
          </a>{" "}
          and on 0808 8020 133.
        </p>
      </Section>
    </>
  );
}
