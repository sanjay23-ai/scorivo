import type { Standing } from "@/lib/api";

/** League table from results in our data. Points only: no deductions, no head-to-head tie-breaks. */
export function StandingsTable({ rows, caption }: { rows: Standing[]; caption: string }) {
  if (!rows.length) return <p className="text-sm text-text-tertiary">No matches played yet this season.</p>;
  const num = "py-4 pl-5 text-right";
  return (
    <div className="overflow-x-auto">
      <table className="tabular w-full text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead className="text-xs text-text-tertiary">
          <tr className="border-b border-border-subtle">
            <th scope="col" className="py-4 pr-5 text-left font-normal"><abbr title="Position">#</abbr></th>
            <th scope="col" className="py-4 text-left font-normal">Team</th>
            <th scope="col" className={`${num} font-normal`}><abbr title="Played">P</abbr></th>
            <th scope="col" className={`${num} hidden font-normal sm:table-cell`}><abbr title="Won">W</abbr></th>
            <th scope="col" className={`${num} hidden font-normal sm:table-cell`}><abbr title="Drawn">D</abbr></th>
            <th scope="col" className={`${num} hidden font-normal sm:table-cell`}><abbr title="Lost">L</abbr></th>
            <th scope="col" className={`${num} font-normal`}><abbr title="Goal difference">GD</abbr></th>
            <th scope="col" className={`${num} font-normal`}><abbr title="Points">Pts</abbr></th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.team.id} className="border-b border-border-subtle last:border-0">
              <td className="py-4 pr-5 text-text-tertiary">{r.position}</td>
              <th scope="row" className="max-w-[180px] truncate py-4 text-left font-normal">{r.team.name}</th>
              <td className={num}>{r.played}</td>
              <td className={`${num} hidden sm:table-cell`}>{r.won}</td>
              <td className={`${num} hidden sm:table-cell`}>{r.drawn}</td>
              <td className={`${num} hidden sm:table-cell`}>{r.lost}</td>
              <td className={num}>{r.goal_difference > 0 ? `+${r.goal_difference}` : r.goal_difference}</td>
              <td className={`${num} font-semibold`}>{r.points}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
