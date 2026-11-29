import { CATEGORY_NAMES, getIndicatorMatches, MATCH_THRESHOLD } from './matchingIndicators';
import './MatchedCard.scss';

const MAX_VISIBLE_CHIPS = 4;

function MatchedCard({ student, sourceValues, onSelect }) {
    const matches = Object.values(CATEGORY_NAMES)
        .flatMap(names => getIndicatorMatches(student, sourceValues, names))
        .filter(match => match.percent >= MATCH_THRESHOLD)
        .sort((a, b) => b.percent - a.percent);

    const visibleChips = matches.slice(0, MAX_VISIBLE_CHIPS);
    const hiddenCount = matches.length - visibleChips.length;
    const overall = Math.round(student?.similarity?.overall ?? 0);

    const handleSelect = () => {
        onSelect(student);
    };

    return (
        <div
            className="MatchedCard"
            onClick={handleSelect}
        >
            <div className="MatchedCard-avatar">
                <svg
                    width="28"
                    height="28"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                >
                    <path d="M22 10v6M2 10l10-5 10 5-10 5z" />
                    <path d="M6 12v5c3 3 9 3 12 0v-5" />
                </svg>
            </div>

            <div className="MatchedCard-info">
                <span className="MatchedCard-id">ID: {student.studentId}</span>
                {student.studentName && <span className="MatchedCard-name">{student.studentName}</span>}
            </div>

            <div className="MatchedCard-percent">{overall}%</div>

            <div className="MatchedCard-chips">
                {visibleChips.map(match => (
                    <span
                        key={match.key}
                        className="MatchedCard-chip"
                    >
                        {match.name}
                    </span>
                ))}
                {hiddenCount > 0 && <span className="MatchedCard-chip MatchedCard-chip--more">+{hiddenCount}</span>}
            </div>
        </div>
    );
}

export default MatchedCard;
