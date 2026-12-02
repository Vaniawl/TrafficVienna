import SwiftUI

/// A compact departure board. The whole surface opens the full station timetable.
struct StationCardView: View {
    let item: NearbyViewModel.Item
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        VStack(alignment: .leading, spacing: Spacing.xs) {
            header
            content
        }
        .padding(Spacing.md)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(DesignColor.cardBackground, in: .rect(cornerRadius: CornerRadius.lg))
        .overlay {
            RoundedRectangle(cornerRadius: CornerRadius.lg)
                .strokeBorder(DesignColor.border)
                .allowsHitTesting(false)
                .accessibilityHidden(true)
        }
        .contentShape(.rect(cornerRadius: CornerRadius.lg))
    }

    private var header: some View {
        HStack(alignment: .top, spacing: Spacing.sm) {
            VStack(alignment: .leading, spacing: Spacing.xxs) {
                Text(item.station.name)
                    .font(.headline)
                    .foregroundStyle(DesignColor.primaryText)
                    .accessibilityAddTraits(.isHeader)

                HStack(spacing: Spacing.sm) {
                    walkingDistance
                        .font(.subheadline)
                        .foregroundStyle(DesignColor.secondaryText)
                        .accessibilityLabel(walkTextForAccessibility)

                    if dynamicTypeSize.isAccessibilitySize {
                        Spacer(minLength: 0)
                        disclosureIndicator
                    }
                }
            }
            .fixedSize(horizontal: false, vertical: true)

            if !dynamicTypeSize.isAccessibilitySize {
                Spacer(minLength: 0)

                disclosureIndicator
            }
        }
        .accessibilityElement(children: .combine)
    }

    private var disclosureIndicator: some View {
        Image(systemName: "chevron.right")
            .font(.system(size: 12, weight: .semibold))
            .foregroundStyle(DesignColor.secondaryText)
            .accessibilityHidden(true)
    }

    @ViewBuilder
    private var walkingDistance: some View {
        if dynamicTypeSize.isAccessibilitySize {
            Text(walkText)
        } else {
            Label(walkText, systemImage: "figure.walk")
        }
    }

    @ViewBuilder
    private var content: some View {
        switch item.departures {
        case .notSupported:
            stationMessage("No live data for this stop")
        case .unavailable:
            stationMessage("Couldn't load departures. Try again.")
                .accessibilityIdentifier("nearby-departures-unavailable")
        case .loading:
            ProgressView()
                .controlSize(.small)
                .tint(DesignColor.accentText)
                .padding(.vertical, Spacing.sm)
                .accessibilityLabel("Loading departures…")
                .accessibilityIdentifier("nearby-departures-loading")
        case .loaded(let rows, let updatedAt, let isStale):
            if isStale {
                Label("Saved data", systemImage: "clock.badge.exclamationmark")
                    .font(.footnote.weight(.medium))
                    .foregroundStyle(DesignColor.warning)
                    .accessibilityLabel("Saved data from \(RelativeTime.updated(since: updatedAt))")
            }
            if rows.isEmpty {
                stationMessage("No departures")
                    .accessibilityIdentifier("nearby-departures-empty")
            } else {
                ForEach(rows) { row in
                    Divider().overlay(DesignColor.separator)
                    DepartureLineRow(
                        lineName: row.line,
                        destination: row.destination,
                        minutes: row.minutes,
                        walkMinutes: isStale ? nil : item.walkMinutes,
                        nextIsLive: row.isLive,
                        showFollowUp: false
                    )
                    .padding(.vertical, Spacing.xxs)
                }
            }
        }
    }

    private func stationMessage(_ title: LocalizedStringKey) -> some View {
        Text(title)
            .font(.subheadline)
            .foregroundStyle(DesignColor.secondaryText)
            .fixedSize(horizontal: false, vertical: true)
            .padding(.vertical, Spacing.xs)
    }

    private var walkText: String {
        let distance = Measurement(value: item.distance.rounded(), unit: UnitLength.meters)
            .formatted(.measurement(width: .abbreviated, usage: .asProvided))
        return String(localized: "\(item.walkMinutes) min · \(distance)")
    }

    private var walkTextForAccessibility: String {
        let distance = Measurement(value: item.distance.rounded(), unit: UnitLength.meters)
            .formatted(.measurement(width: .wide, usage: .asProvided))
        return String(localized: "Walking approximately \(item.walkMinutes) minutes, \(distance) away")
    }
}
