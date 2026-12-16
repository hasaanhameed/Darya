import type { Metadata } from "next";

import { TextPage, TextSection } from "@/components/layout/TextPage";

export const metadata: Metadata = { title: "Data and method | Darya" };

// Coverage as loaded in the project database. Keep in step with docs/DATA.md.
const SOURCES = [
  { name: "WAPDA daily reports", gives: "Measured flow and reservoir level", coverage: "6 stations, Jul 2022 to Oct 2026" },
  { name: "FFC flood reports, daily", gives: "Measured flow in the flood season", coverage: "19 stations, Jul to Oct, 2014 to 2018 and 2020 to 2023" },
  { name: "FFC flood reports, yearly", gives: "Highest measured flow of each year", coverage: "19 stations, 2010 to 2025" },
  { name: "GloFAS", gives: "Modelled river flow", coverage: "21 stations, 2015 to Nov 2026" },
  { name: "GPM IMERG", gives: "Rainfall seen from satellites", coverage: "21 catchments, 2015 to Nov 2026" },
  { name: "Sentinel-1", gives: "Flood water seen by radar, even through cloud", coverage: "20 reaches, Jun to Oct, 2022 to 2026" },
  { name: "PMD rain gauges", gives: "Measured rainfall", coverage: "116 stations, 1981 to 2015" },
  { name: "HydroRIVERS", gives: "The course of each river", coverage: "20 reaches" },
  { name: "Federal Flood Commission", gives: "Flood limits for each site", coverage: "20 of our 21 stations" },
];

const STEPS = [
  { name: "Collect", detail: "Bring in river, rainfall and satellite data, and keep the original files unchanged." },
  { name: "Check", detail: "Flag values that look wrong. Suspect values are marked, never quietly corrected." },
  { name: "Combine", detail: "Keep a dated record for every station and river reach. This is the digital twin." },
  { name: "Forecast", detail: "Predict flow 1 to 3 days ahead, with a likely range." },
  { name: "Assess", detail: "Compare the flow with the FFC flood limits and give the reasons for each risk level." },
];

export default function SourcesPage() {
  return (
    <TextPage
      title="Data and method"
      intro="Darya is a digital twin of the Indus river system: a dated record of the rivers, built from several data sources, that is used to look ahead."
    >
      <TextSection title="How it is designed to work">
        <ol className="flex max-w-2xl list-decimal flex-col gap-1 pl-5">
          {STEPS.map(({ name, detail }) => (
            <li key={name}>
              <span className="font-semibold">{name}.</span> {detail}
            </li>
          ))}
        </ol>
      </TextSection>

      <TextSection title="Where the data comes from">
        <table className="w-full">
          <thead className="border-b border-rule-strong text-left text-ink-2">
            <tr>
              <th className="py-2 pr-4 font-medium">Source</th>
              <th className="py-2 pr-4 font-medium">What it gives</th>
              <th className="py-2 font-medium">What we have collected</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {SOURCES.map(({ name, gives, coverage }) => (
              <tr key={name}>
                <th scope="row" className="py-2 pr-4 text-left font-medium">
                  {name}
                </th>
                <td className="py-2 pr-4">{gives}</td>
                <td className="py-2">{coverage}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TextSection>

      <TextSection title="Measured and modelled flow">
        <p className="max-w-2xl">
          Measured flow comes from gauges at dams and barrages. Where we have no gauge data, we use modelled flow from
          GloFAS. It follows the seasons well but missed the 2022 flood peaks, so reaches that rely on it are drawn as
          dashed lines on the map.
        </p>
      </TextSection>

      <TextSection title="Official warnings">
        <p className="max-w-2xl">
          Darya is a final-year research project and does not issue flood warnings. For official warnings, see{" "}
          <a href="https://ffd.pmd.gov.pk" className="text-channel underline" target="_blank" rel="noreferrer">
            PMD-FFD
          </a>
          .
        </p>
      </TextSection>
    </TextPage>
  );
}
