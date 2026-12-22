# @disha/api-client@1.0.0

A TypeScript SDK client for the localhost API.

## Usage

First, install the SDK from npm.

```bash
npm install @disha/api-client --save
```

Next, try it out.


```ts
import {
  Configuration,
  DefaultApi,
} from '@disha/api-client';
import type { ServeSpaFullPathGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new DefaultApi();

  const body = {
    // string
    fullPath: fullPath_example,
  } satisfies ServeSpaFullPathGetRequest;

  try {
    const data = await api.serveSpaFullPathGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```


## Documentation

### API Endpoints

All URIs are relative to *http://localhost*

| Class | Method | HTTP request | Description
| ----- | ------ | ------------ | -------------
*DefaultApi* | [**serveSpaFullPathGet**](docs/DefaultApi.md#servespafullpathget) | **GET** /{full_path} | Serve Spa
*FusionApi* | [**getDataFusionStatusApiFusionStatusGet**](docs/FusionApi.md#getdatafusionstatusapifusionstatusget) | **GET** /api/fusion/status | Get Data Fusion Status
*FusionApi* | [**getH2hMatchupDetailApiFusionMatchupsBatterIdBowlerIdGet**](docs/FusionApi.md#geth2hmatchupdetailapifusionmatchupsbatteridbowleridget) | **GET** /api/fusion/matchups/{batter_id}/{bowler_id} | Get H2H Matchup Detail
*FusionApi* | [**getLiveTriggerStatusApiTriggerStatusMatchIdGet**](docs/FusionApi.md#getlivetriggerstatusapitriggerstatusmatchidget) | **GET** /api/trigger/status/{match_id} | Get Live Trigger Status
*FusionApi* | [**runDataFusionPipelineEndpointApiFusionRunPipelinePost**](docs/FusionApi.md#rundatafusionpipelineendpointapifusionrunpipelinepost) | **POST** /api/fusion/run-pipeline | Run Data Fusion Pipeline Endpoint
*FusionApi* | [**triggerAdvanceCutoffApiTriggerAdvanceCutoffMatchIdPost**](docs/FusionApi.md#triggeradvancecutoffapitriggeradvancecutoffmatchidpost) | **POST** /api/trigger/advance-cutoff/{match_id} | Trigger Advance Cutoff
*FusionApi* | [**triggerSimulateLineupApiTriggerSimulateLineupMatchIdPost**](docs/FusionApi.md#triggersimulatelineupapitriggersimulatelineupmatchidpost) | **POST** /api/trigger/simulate-lineup/{match_id} | Trigger Simulate Lineup
*FusionApi* | [**triggerSimulateTossApiTriggerSimulateTossMatchIdPost**](docs/FusionApi.md#triggersimulatetossapitriggersimulatetossmatchidpost) | **POST** /api/trigger/simulate-toss/{match_id} | Trigger Simulate Toss
*HealthApi* | [**get2026ScheduleApiDatasets2026ScheduleGet**](docs/HealthApi.md#get2026scheduleapidatasets2026scheduleget) | **GET** /api/datasets/2026-schedule | Get 2026 Schedule
*HealthApi* | [**getBattleMatrixApiMatchupsGet**](docs/HealthApi.md#getbattlematrixapimatchupsget) | **GET** /api/matchups | Get Battle Matrix
*HealthApi* | [**getCricketdataLiveApiCricketdataLiveGet**](docs/HealthApi.md#getcricketdataliveapicricketdataliveget) | **GET** /api/cricketdata/live | Get Cricketdata Live
*HealthApi* | [**getDataApiDataGet**](docs/HealthApi.md#getdataapidataget) | **GET** /api/data | Get Data
*HealthApi* | [**getDataSourcesStatusApiDataSourcesStatusGet**](docs/HealthApi.md#getdatasourcesstatusapidatasourcesstatusget) | **GET** /api/data-sources/status | Get Data Sources Status
*HealthApi* | [**getDuckdbStatsApiCricsheetDuckdbStatsGet**](docs/HealthApi.md#getduckdbstatsapicricsheetduckdbstatsget) | **GET** /api/cricsheet/duckdb-stats | Get Duckdb Stats
*HealthApi* | [**getGrandLeagueTeamsApiTeamsGet**](docs/HealthApi.md#getgrandleagueteamsapiteamsget) | **GET** /api/teams | Get Grand League Teams
*HealthApi* | [**getGrandLeagueTeamsApiTeamsPortfolioGet**](docs/HealthApi.md#getgrandleagueteamsapiteamsportfolioget) | **GET** /api/teams/portfolio | Get Grand League Teams
*HealthApi* | [**getHealthApiHealthGet**](docs/HealthApi.md#gethealthapihealthget) | **GET** /api/health | Get Health
*HealthApi* | [**getModelValidationEndpointApiModelValidationGet**](docs/HealthApi.md#getmodelvalidationendpointapimodelvalidationget) | **GET** /api/model/validation | Get Model Validation Endpoint
*HealthApi* | [**getPlayerHistoryEndpointApiPlayersPlayerIdHistoryGet**](docs/HealthApi.md#getplayerhistoryendpointapiplayersplayeridhistoryget) | **GET** /api/players/{player_id}/history | Get Player History Endpoint
*HealthApi* | [**getProvidersStatusApiProvidersStatusGet**](docs/HealthApi.md#getprovidersstatusapiprovidersstatusget) | **GET** /api/providers/status | Get Providers Status
*HealthApi* | [**getSpecificMatchupApiMatchupsBatterIdBowlerIdGet**](docs/HealthApi.md#getspecificmatchupapimatchupsbatteridbowleridget) | **GET** /api/matchups/{batter_id}/{bowler_id} | Get Specific Matchup
*HealthApi* | [**getTenScenariosApiOrtoolsTenScenariosGet**](docs/HealthApi.md#gettenscenariosapiortoolstenscenariosget) | **GET** /api/ortools/ten-scenarios | Get Ten Scenarios
*HealthApi* | [**retiredCommercialProviderApiRoanuzFantasyPointsMatchKeyGet**](docs/HealthApi.md#retiredcommercialproviderapiroanuzfantasypointsmatchkeyget) | **GET** /api/roanuz/fantasy-points/{match_key} | Retired Commercial Provider
*HealthApi* | [**retiredCommercialProviderApiRoanuzMatchMatchKeyGet**](docs/HealthApi.md#retiredcommercialproviderapiroanuzmatchmatchkeyget) | **GET** /api/roanuz/match/{match_key} | Retired Commercial Provider
*HealthApi* | [**retiredCommercialProviderApiSportmonksFixtureFixtureIdGet**](docs/HealthApi.md#retiredcommercialproviderapisportmonksfixturefixtureidget) | **GET** /api/sportmonks/fixture/{fixture_id} | Retired Commercial Provider
*HealthApi* | [**retiredCommercialProviderApiSportmonksLivescoresGet**](docs/HealthApi.md#retiredcommercialproviderapisportmonkslivescoresget) | **GET** /api/sportmonks/livescores | Retired Commercial Provider
*LineupOptimizationApi* | [**getSavedTeamApiV1LineupTeamsSavedTeamIdGet**](docs/LineupOptimizationApi.md#getsavedteamapiv1lineupteamssavedteamidget) | **GET** /api/v1/lineup/teams/saved/{team_id} | Get Saved Team
*LineupOptimizationApi* | [**listSavedTeamsApiV1LineupTeamsSavedGet**](docs/LineupOptimizationApi.md#listsavedteamsapiv1lineupteamssavedget) | **GET** /api/v1/lineup/teams/saved | List Saved Teams
*LineupOptimizationApi* | [**oneBestGlTeamApiV1LineupOneBestGlPost**](docs/LineupOptimizationApi.md#onebestglteamapiv1lineuponebestglpost) | **POST** /api/v1/lineup/one-best-gl | One Best Gl Team
*LineupOptimizationApi* | [**optimizeLineupApiV1LineupOptimizePost**](docs/LineupOptimizationApi.md#optimizelineupapiv1lineupoptimizepost) | **POST** /api/v1/lineup/optimize | Optimize Lineup
*LineupOptimizationApi* | [**saveTeamApiV1LineupTeamsSavePost**](docs/LineupOptimizationApi.md#saveteamapiv1lineupteamssavepost) | **POST** /api/v1/lineup/teams/save | Save Team
*MatchWorkflowApi* | [**confirmXiApiV1MatchXiConfirmPost**](docs/MatchWorkflowApi.md#confirmxiapiv1matchxiconfirmpost) | **POST** /api/v1/match/xi/confirm | Confirm Xi
*MatchWorkflowApi* | [**getLifecycleApiV1MatchLifecycleMatchIdGet**](docs/MatchWorkflowApi.md#getlifecycleapiv1matchlifecyclematchidget) | **GET** /api/v1/match/lifecycle/{match_id} | Get Lifecycle
*MatchWorkflowApi* | [**glOptimizeApiV1MatchGlOptimizeMatchIdPost**](docs/MatchWorkflowApi.md#gloptimizeapiv1matchgloptimizematchidpost) | **POST** /api/v1/match/gl/optimize/{match_id} | Gl Optimize
*MatchWorkflowApi* | [**playerIntelligenceApiV1MatchPlayerIntelligenceMatchIdPlayerIdGet**](docs/MatchWorkflowApi.md#playerintelligenceapiv1matchplayerintelligencematchidplayeridget) | **GET** /api/v1/match/player-intelligence/{match_id}/{player_id} | Player Intelligence
*MatchWorkflowApi* | [**postTossRecalculationApiV1MatchPostTossRecalcMatchIdPost**](docs/MatchWorkflowApi.md#posttossrecalculationapiv1matchposttossrecalcmatchidpost) | **POST** /api/v1/match/post-toss-recalc/{match_id} | Post Toss Recalculation
*MatchWorkflowApi* | [**preMatchResearchApiV1MatchPreMatchResearchMatchIdGet**](docs/MatchWorkflowApi.md#prematchresearchapiv1matchprematchresearchmatchidget) | **GET** /api/v1/match/pre-match-research/{match_id} | Pre Match Research
*MatchWorkflowApi* | [**recordTossApiV1MatchTossPost**](docs/MatchWorkflowApi.md#recordtossapiv1matchtosspost) | **POST** /api/v1/match/toss | Record Toss
*MatchWorkflowApi* | [**registerMatchApiV1MatchRegisterPost**](docs/MatchWorkflowApi.md#registermatchapiv1matchregisterpost) | **POST** /api/v1/match/register | Register Match
*MatchWorkflowApi* | [**registerMatchupDataApiV1MatchMatchupDataPost**](docs/MatchWorkflowApi.md#registermatchupdataapiv1matchmatchupdatapost) | **POST** /api/v1/match/matchup-data | Register Matchup Data
*MatchWorkflowApi* | [**registerPlayerPoolApiV1MatchPlayerPoolPost**](docs/MatchWorkflowApi.md#registerplayerpoolapiv1matchplayerpoolpost) | **POST** /api/v1/match/player-pool | Register Player Pool
*MatchesApi* | [**getAllPlayersIntelligenceApiPlayersGet**](docs/MatchesApi.md#getallplayersintelligenceapiplayersget) | **GET** /api/players | Get All Players Intelligence
*MatchesApi* | [**getAllVenuePitchIntelligenceApiVenuesGet**](docs/MatchesApi.md#getallvenuepitchintelligenceapivenuesget) | **GET** /api/venues | Get All Venue Pitch Intelligence
*MatchesApi* | [**getCricsheetMatchesApiCricsheetMatchesGet**](docs/MatchesApi.md#getcricsheetmatchesapicricsheetmatchesget) | **GET** /api/cricsheet/matches | Get Cricsheet Matches
*MatchesApi* | [**getCurrentMatchApiMatchCurrentGet**](docs/MatchesApi.md#getcurrentmatchapimatchcurrentget) | **GET** /api/match/current | Get Current Match
*MatchesApi* | [**getDailySyncedMatchesApiSyncDailyMatchesGet**](docs/MatchesApi.md#getdailysyncedmatchesapisyncdailymatchesget) | **GET** /api/sync/daily-matches | Get Daily Synced Matches
*MatchesApi* | [**getDuckdbDeliveriesApiDuckdbDeliveriesGet**](docs/MatchesApi.md#getduckdbdeliveriesapiduckdbdeliveriesget) | **GET** /api/duckdb/deliveries | Get Duckdb Deliveries
*MatchesApi* | [**getFullStateApiStateGet**](docs/MatchesApi.md#getfullstateapistateget) | **GET** /api/state | Get Full State
*MatchesApi* | [**getLiveMatchesApiLiveMatchesGet**](docs/MatchesApi.md#getlivematchesapilivematchesget) | **GET** /api/live/matches | Get Live Matches
*MatchesApi* | [**getLiveTossFeedApiLiveTossFeedGet**](docs/MatchesApi.md#getlivetossfeedapilivetossfeedget) | **GET** /api/live/toss-feed | Get Live Toss Feed
*MatchesApi* | [**getMatchCommentaryAndScorecardApiSyncMatchCommentaryMatchIdGet**](docs/MatchesApi.md#getmatchcommentaryandscorecardapisyncmatchcommentarymatchidget) | **GET** /api/sync/match-commentary/{match_id} | Get Match Commentary And Scorecard
*MatchesApi* | [**getMatchesCatalogApiCatalogGet**](docs/MatchesApi.md#getmatchescatalogapicatalogget) | **GET** /api/catalog | Get Matches Catalog
*MatchesApi* | [**getMatchesCatalogApiMatchesGet**](docs/MatchesApi.md#getmatchescatalogapimatchesget) | **GET** /api/matches | Get Matches Catalog
*MatchesApi* | [**getOriginalCricsheetScorecardApiCricsheetScorecardMatchIdGet**](docs/MatchesApi.md#getoriginalcricsheetscorecardapicricsheetscorecardmatchidget) | **GET** /api/cricsheet/scorecard/{match_id} | Get Original Cricsheet Scorecard
*MatchesApi* | [**getSeriesFixturesApiSeriesFixturesGet**](docs/MatchesApi.md#getseriesfixturesapiseriesfixturesget) | **GET** /api/series/fixtures | Get Series Fixtures
*MatchesApi* | [**getSingleVenuePitchIntelligenceApiVenuesVenueQueryGet**](docs/MatchesApi.md#getsinglevenuepitchintelligenceapivenuesvenuequeryget) | **GET** /api/venues/{venue_query} | Get Single Venue Pitch Intelligence
*MatchesApi* | [**getUnifiedLiveMatchApiHubUnifiedMatchGet**](docs/MatchesApi.md#getunifiedlivematchapihubunifiedmatchget) | **GET** /api/hub/unified-match | Get Unified Live Match
*MatchesApi* | [**getVenuePlayerStatsApiVenuePlayerStatsGet**](docs/MatchesApi.md#getvenueplayerstatsapivenueplayerstatsget) | **GET** /api/venue/player-stats | Get Venue Player Stats
*MatchesApi* | [**ingestMatchEndpointApiMatchIngestPost**](docs/MatchesApi.md#ingestmatchendpointapimatchingestpost) | **POST** /api/match/ingest | Ingest Match Endpoint
*MatchesApi* | [**loadCricsheetMatchEndpointApiCricsheetLoadMatchIdPost**](docs/MatchesApi.md#loadcricsheetmatchendpointapicricsheetloadmatchidpost) | **POST** /api/cricsheet/load/{match_id} | Load Cricsheet Match Endpoint
*MatchesApi* | [**loadLiveMatchEndpointApiLiveLoadMatchIdPost**](docs/MatchesApi.md#loadlivematchendpointapiliveloadmatchidpost) | **POST** /api/live/load/{match_id} | Load Live Match Endpoint
*MatchesApi* | [**resolvePlayerIdentityApiPlayerResolveGet**](docs/MatchesApi.md#resolveplayeridentityapiplayerresolveget) | **GET** /api/player/resolve | Resolve Player Identity
*OptimizationApi* | [**exportLineupsCsvApiExportCsvGet**](docs/OptimizationApi.md#exportlineupscsvapiexportcsvget) | **GET** /api/export/csv | Export Lineups Csv
*OptimizationApi* | [**generateGlTeamsEndpointApiGeneratePost**](docs/OptimizationApi.md#generateglteamsendpointapigeneratepost) | **POST** /api/generate | Generate Gl Teams Endpoint
*OptimizationApi* | [**generateGlTeamsEndpointGeneratePost**](docs/OptimizationApi.md#generateglteamsendpointgeneratepost) | **POST** /generate | Generate Gl Teams Endpoint
*OptimizationApi* | [**getBayesianShrinkageApiBayesShrinkageGet**](docs/OptimizationApi.md#getbayesianshrinkageapibayesshrinkageget) | **GET** /api/bayes/shrinkage | Get Bayesian Shrinkage
*OptimizationApi* | [**getGlMatchOddsApiOddsMatchIdGet**](docs/OptimizationApi.md#getglmatchoddsapioddsmatchidget) | **GET** /api/odds/{match_id} | Get Gl Match Odds
*OptimizationApi* | [**getGlMatchOddsOddsMatchIdGet**](docs/OptimizationApi.md#getglmatchoddsoddsmatchidget) | **GET** /odds/{match_id} | Get Gl Match Odds
*OptimizationApi* | [**getGlMatchPlayersApiMatchesMatchIdPlayersGet**](docs/OptimizationApi.md#getglmatchplayersapimatchesmatchidplayersget) | **GET** /api/matches/{match_id}/players | Get Gl Match Players
*OptimizationApi* | [**getGlMatchPlayersMatchesMatchIdPlayersGet**](docs/OptimizationApi.md#getglmatchplayersmatchesmatchidplayersget) | **GET** /matches/{match_id}/players | Get Gl Match Players
*OptimizationApi* | [**getGlMatchVenueApiMatchesMatchIdVenueGet**](docs/OptimizationApi.md#getglmatchvenueapimatchesmatchidvenueget) | **GET** /api/matches/{match_id}/venue | Get Gl Match Venue
*OptimizationApi* | [**getGlMatchVenueMatchesMatchIdVenueGet**](docs/OptimizationApi.md#getglmatchvenuematchesmatchidvenueget) | **GET** /matches/{match_id}/venue | Get Gl Match Venue
*OptimizationApi* | [**getGlMatchesRootMatchesGet**](docs/OptimizationApi.md#getglmatchesrootmatchesget) | **GET** /matches | Get Gl Matches Root
*OptimizationApi* | [**getOddsDevigApiOddsDevigGet**](docs/OptimizationApi.md#getoddsdevigapioddsdevigget) | **GET** /api/odds/devig | Get Odds Devig
*OptimizationApi* | [**getOrtoolsLineupsApiLineupsGet**](docs/OptimizationApi.md#getortoolslineupsapilineupsget) | **GET** /api/lineups | Get Ortools Lineups
*OptimizationApi* | [**getOrtoolsLineupsApiOrtoolsOptimizeGet**](docs/OptimizationApi.md#getortoolslineupsapiortoolsoptimizeget) | **GET** /api/ortools/optimize | Get Ortools Lineups
*OptimizationApi* | [**getSavedGlTeamEntriesApiTeamsSavedGet**](docs/OptimizationApi.md#getsavedglteamentriesapiteamssavedget) | **GET** /api/teams/saved | Get Saved Gl Team Entries
*OptimizationApi* | [**getSavedGlTeamEntriesTeamsSavedGet**](docs/OptimizationApi.md#getsavedglteamentriesteamssavedget) | **GET** /teams/saved | Get Saved Gl Team Entries
*OptimizationApi* | [**getXgboostForecastApiXgboostForecastGet**](docs/OptimizationApi.md#getxgboostforecastapixgboostforecastget) | **GET** /api/xgboost/forecast | Get Xgboost Forecast
*OptimizationApi* | [**queryAiAnalystApiAnalystQueryGet**](docs/OptimizationApi.md#queryaianalystapianalystqueryget) | **GET** /api/analyst/query | Query Ai Analyst
*OptimizationApi* | [**saveGlTeamEntryApiTeamsSavePost**](docs/OptimizationApi.md#saveglteamentryapiteamssavepost) | **POST** /api/teams/save | Save Gl Team Entry
*OptimizationApi* | [**saveGlTeamEntryTeamsSavePost**](docs/OptimizationApi.md#saveglteamentryteamssavepost) | **POST** /teams/save | Save Gl Team Entry
*OptimizationApi* | [**simulateGlTeamsEndpointApiSimulatePost**](docs/OptimizationApi.md#simulateglteamsendpointapisimulatepost) | **POST** /api/simulate | Simulate Gl Teams Endpoint
*OptimizationApi* | [**simulateGlTeamsEndpointSimulatePost**](docs/OptimizationApi.md#simulateglteamsendpointsimulatepost) | **POST** /simulate | Simulate Gl Teams Endpoint
*OptimizationApi* | [**simulateRainOversApiRainSimulateGet**](docs/OptimizationApi.md#simulaterainoversapirainsimulateget) | **GET** /api/rain/simulate | Simulate Rain Overs
*OracleApi* | [**getDlsTargetApiMatchupsDlsGet**](docs/OracleApi.md#getdlstargetapimatchupsdlsget) | **GET** /api/matchups/dls | Get Dls Target
*OracleApi* | [**getMatchupH2hApiMatchupsH2hGet**](docs/OracleApi.md#getmatchuph2hapimatchupsh2hget) | **GET** /api/matchups/h2h | Get Matchup H2H
*OracleApi* | [**getOraclePlayerPropsApiOraclePlayerPropsGet**](docs/OracleApi.md#getoracleplayerpropsapioracleplayerpropsget) | **GET** /api/oracle/player-props | Get Oracle Player Props
*OracleApi* | [**getOracleTeamPhaseApiOracleTeamPhaseTeamNameGet**](docs/OracleApi.md#getoracleteamphaseapioracleteamphaseteamnameget) | **GET** /api/oracle/team-phase/{team_name} | Get Oracle Team Phase
*OracleApi* | [**getOracleTeamsApiOracleTeamsGet**](docs/OracleApi.md#getoracleteamsapioracleteamsget) | **GET** /api/oracle/teams | Get Oracle Teams
*OracleApi* | [**getOracleValueBetsApiOracleValueBetsGet**](docs/OracleApi.md#getoraclevaluebetsapioraclevaluebetsget) | **GET** /api/oracle/value-bets | Get Oracle Value Bets
*OracleApi* | [**getPitchBoundariesApiPitchBoundaryGeometryGet**](docs/OracleApi.md#getpitchboundariesapipitchboundarygeometryget) | **GET** /api/pitch/boundary-geometry | Get Pitch Boundaries
*OracleApi* | [**getPitchDegradationApiPitchDegradationGet**](docs/OracleApi.md#getpitchdegradationapipitchdegradationget) | **GET** /api/pitch/degradation | Get Pitch Degradation
*OracleApi* | [**getPitchHawkeyeApiPitchHawkeyeGet**](docs/OracleApi.md#getpitchhawkeyeapipitchhawkeyeget) | **GET** /api/pitch/hawkeye | Get Pitch Hawkeye
*OracleApi* | [**getProjectedScoreApiOracleProjectedScoreGet**](docs/OracleApi.md#getprojectedscoreapioracleprojectedscoreget) | **GET** /api/oracle/projected-score | Get Projected Score
*OracleApi* | [**getWinProbabilityApiOracleWinProbabilityGet**](docs/OracleApi.md#getwinprobabilityapioraclewinprobabilityget) | **GET** /api/oracle/win-probability | Get Win Probability
*PortalApi* | [**getBacktestingReplaysApiBacktestingReplaysGet**](docs/PortalApi.md#getbacktestingreplaysapibacktestingreplaysget) | **GET** /api/backtesting/replays | Get Backtesting Replays
*PortalApi* | [**getBoundedNudgesApiPortalBoundedNudgesGet**](docs/PortalApi.md#getboundednudgesapiportalboundednudgesget) | **GET** /api/portal/bounded-nudges | Get Bounded Nudges
*PortalApi* | [**getOwnershipLeverageApiPortalOwnershipLeverageGet**](docs/PortalApi.md#getownershipleverageapiportalownershipleverageget) | **GET** /api/portal/ownership-leverage | Get Ownership Leverage
*PortalApi* | [**getPortalMatchDataApiPortalMatchDataGet**](docs/PortalApi.md#getportalmatchdataapiportalmatchdataget) | **GET** /api/portal/match-data | Get Portal Match Data
*PortalApi* | [**getPortalMatchRosterApiPortalRosterGet**](docs/PortalApi.md#getportalmatchrosterapiportalrosterget) | **GET** /api/portal/roster | Get Portal Match Roster
*PortalApi* | [**getPortalMatchesCatalogApiPortalMatchesGet**](docs/PortalApi.md#getportalmatchescatalogapiportalmatchesget) | **GET** /api/portal/matches | Get Portal Matches Catalog
*PortalApi* | [**indexLegacyGet**](docs/PortalApi.md#indexlegacyget) | **GET** /legacy | Index
*PortalApi* | [**livePortalPortalGet**](docs/PortalApi.md#liveportalportalget) | **GET** /portal | Live Portal
*PortalApi* | [**runDfsContestSimulationApiPortalDfsContestSimGet**](docs/PortalApi.md#rundfscontestsimulationapiportaldfscontestsimget) | **GET** /api/portal/dfs-contest-sim | Run Dfs Contest Simulation
*PortalApi* | [**solvePortalLineupApiPortalSolveLineupGet**](docs/PortalApi.md#solveportallineupapiportalsolvelineupget) | **GET** /api/portal/solve-lineup | Solve Portal Lineup
*PortalApi* | [**solvePortalLineupApiPortalSolveLineupPost**](docs/PortalApi.md#solveportallineupapiportalsolvelineuppost) | **POST** /api/portal/solve-lineup | Solve Portal Lineup
*ResearchIntelligenceApi* | [**analyzeApiIntelligenceAnalyzePost**](docs/ResearchIntelligenceApi.md#analyzeapiintelligenceanalyzepost) | **POST** /api/intelligence/analyze | Analyze
*ResearchIntelligenceApi* | [**getReportApiIntelligenceReportMatchIdGet**](docs/ResearchIntelligenceApi.md#getreportapiintelligencereportmatchidget) | **GET** /api/intelligence/report/{match_id} | Get Report
*ResearchIntelligenceApi* | [**intelligenceStatusApiIntelligenceStatusGet**](docs/ResearchIntelligenceApi.md#intelligencestatusapiintelligencestatusget) | **GET** /api/intelligence/status | Intelligence Status
*ResearchIntelligenceApi* | [**listIntelligenceModelsApiIntelligenceModelsGet**](docs/ResearchIntelligenceApi.md#listintelligencemodelsapiintelligencemodelsget) | **GET** /api/intelligence/models | List Intelligence Models
*StableResearchApiApi* | [**datedMatchupEvidenceApiV1EvidenceMatchupGet**](docs/StableResearchApiApi.md#datedmatchupevidenceapiv1evidencematchupget) | **GET** /api/v1/evidence/matchup | Dated Matchup Evidence
*StableResearchApiApi* | [**evaluationApiV1EvaluationGet**](docs/StableResearchApiApi.md#evaluationapiv1evaluationget) | **GET** /api/v1/evaluation | Evaluation
*StableResearchApiApi* | [**fixtureRosterApiV1FixturesFixtureIdRosterGet**](docs/StableResearchApiApi.md#fixturerosterapiv1fixturesfixtureidrosterget) | **GET** /api/v1/fixtures/{fixture_id}/roster | Fixture Roster
*StableResearchApiApi* | [**freeBrowserPoolApiV1FreeBrowserPoolPost**](docs/StableResearchApiApi.md#freebrowserpoolapiv1freebrowserpoolpost) | **POST** /api/v1/free/browser-pool | Free Browser Pool
*StableResearchApiApi* | [**freeGenerateAndStoreApiV1FreeMatchesMatchIdGeneratePost**](docs/StableResearchApiApi.md#freegenerateandstoreapiv1freematchesmatchidgeneratepost) | **POST** /api/v1/free/matches/{match_id}/generate | Free Generate And Store
*StableResearchApiApi* | [**freeLatestReportApiV1FreeMatchesMatchIdLatestReportGet**](docs/StableResearchApiApi.md#freelatestreportapiv1freematchesmatchidlatestreportget) | **GET** /api/v1/free/matches/{match_id}/latest-report | Free Latest Report
*StableResearchApiApi* | [**freeMatchResearchApiV1FreeMatchesMatchIdGet**](docs/StableResearchApiApi.md#freematchresearchapiv1freematchesmatchidget) | **GET** /api/v1/free/matches/{match_id} | Free Match Research
*StableResearchApiApi* | [**freeRecommendationsApiV1FreeMatchesMatchIdRecommendationsGet**](docs/StableResearchApiApi.md#freerecommendationsapiv1freematchesmatchidrecommendationsget) | **GET** /api/v1/free/matches/{match_id}/recommendations | Free Recommendations
*StableResearchApiApi* | [**freeRegisterFixtureApiV1FreeFixturesPost**](docs/StableResearchApiApi.md#freeregisterfixtureapiv1freefixturespost) | **POST** /api/v1/free/fixtures | Free Register Fixture
*StableResearchApiApi* | [**freeScorecardApiV1FreeScorecardsMatchIdGet**](docs/StableResearchApiApi.md#freescorecardapiv1freescorecardsmatchidget) | **GET** /api/v1/free/scorecards/{match_id} | Free Scorecard
*StableResearchApiApi* | [**freeScorecardObservationApiV1FreeScorecardObservationsPost**](docs/StableResearchApiApi.md#freescorecardobservationapiv1freescorecardobservationspost) | **POST** /api/v1/free/scorecard-observations | Free Scorecard Observation
*StableResearchApiApi* | [**freeSyncWbblArchiveApiV1FreeWbblSyncPost**](docs/StableResearchApiApi.md#freesyncwbblarchiveapiv1freewbblsyncpost) | **POST** /api/v1/free/wbbl/sync | Free Sync Wbbl Archive
*StableResearchApiApi* | [**freeTossObservationApiV1FreeTossObservationsPost**](docs/StableResearchApiApi.md#freetossobservationapiv1freetossobservationspost) | **POST** /api/v1/free/toss-observations | Free Toss Observation
*StableResearchApiApi* | [**freeWatchlistApiV1FreeWatchlistGet**](docs/StableResearchApiApi.md#freewatchlistapiv1freewatchlistget) | **GET** /api/v1/free/watchlist | Free Watchlist
*StableResearchApiApi* | [**freeWbblHistoryApiV1FreeWbblHistoryPlayerNameGet**](docs/StableResearchApiApi.md#freewbblhistoryapiv1freewbblhistoryplayernameget) | **GET** /api/v1/free/wbbl-history/{player_name} | Free Wbbl History
*StableResearchApiApi* | [**freeWbblMatchupApiV1FreeWbblMatchupGet**](docs/StableResearchApiApi.md#freewbblmatchupapiv1freewbblmatchupget) | **GET** /api/v1/free/wbbl-matchup | Free Wbbl Matchup
*StableResearchApiApi* | [**freeXiObservationApiV1FreeXiObservationsPost**](docs/StableResearchApiApi.md#freexiobservationapiv1freexiobservationspost) | **POST** /api/v1/free/xi-observations | Free Xi Observation
*StableResearchApiApi* | [**listEnginesApiV1EnginesGet**](docs/StableResearchApiApi.md#listenginesapiv1enginesget) | **GET** /api/v1/engines | List Engines
*StableResearchApiApi* | [**listFixturesApiV1FixturesGet**](docs/StableResearchApiApi.md#listfixturesapiv1fixturesget) | **GET** /api/v1/fixtures | List Fixtures
*StableResearchApiApi* | [**liveProviderReadinessApiV1LiveProvidersGet**](docs/StableResearchApiApi.md#liveproviderreadinessapiv1liveprovidersget) | **GET** /api/v1/live/providers | Live Provider Readiness
*StableResearchApiApi* | [**optimizeApiV1OptimizePost**](docs/StableResearchApiApi.md#optimizeapiv1optimizepost) | **POST** /api/v1/optimize | Optimize
*StableResearchApiApi* | [**outOfTimeModelEvaluationApiV1EvaluationModelGet**](docs/StableResearchApiApi.md#outoftimemodelevaluationapiv1evaluationmodelget) | **GET** /api/v1/evaluation/model | Out Of Time Model Evaluation
*StableResearchApiApi* | [**ownershipEstimationStatusApiV1OwnershipEstimationStatusGet**](docs/StableResearchApiApi.md#ownershipestimationstatusapiv1ownershipestimationstatusget) | **GET** /api/v1/ownership/estimation-status | Ownership Estimation Status
*StableResearchApiApi* | [**researchReadinessApiV1ReadinessGet**](docs/StableResearchApiApi.md#researchreadinessapiv1readinessget) | **GET** /api/v1/readiness | Research Readiness
*StableResearchApiApi* | [**scoreApiV1ScorePost**](docs/StableResearchApiApi.md#scoreapiv1scorepost) | **POST** /api/v1/score | Score
*StableResearchApiApi* | [**scoreObservedEvidenceApiV1ScoreEvidencePost**](docs/StableResearchApiApi.md#scoreobservedevidenceapiv1scoreevidencepost) | **POST** /api/v1/score/evidence | Score Observed Evidence
*StableResearchApiApi* | [**scoringRulesApiV1ScoringRulesGet**](docs/StableResearchApiApi.md#scoringrulesapiv1scoringrulesget) | **GET** /api/v1/scoring/rules | Scoring Rules
*StableResearchApiApi* | [**verifiedLiveXiApiV1LiveVerifyXiPost**](docs/StableResearchApiApi.md#verifiedlivexiapiv1liveverifyxipost) | **POST** /api/v1/live/verify-xi | Verified Live Xi


### Models

- [BrowserPlayer](docs/BrowserPlayer.md)
- [BrowserPoolSnapshot](docs/BrowserPoolSnapshot.md)
- [EvidenceScoreRequest](docs/EvidenceScoreRequest.md)
- [Fixture](docs/Fixture.md)
- [GLOptimizeRequest](docs/GLOptimizeRequest.md)
- [GlEngineApiV1OptimizeRequest](docs/GlEngineApiV1OptimizeRequest.md)
- [GlEngineTeamsOptimizeRequest](docs/GlEngineTeamsOptimizeRequest.md)
- [HTTPValidationError](docs/HTTPValidationError.md)
- [Identity](docs/Identity.md)
- [LiveXIRequest](docs/LiveXIRequest.md)
- [LocationInner](docs/LocationInner.md)
- [MatchRegisterRequest](docs/MatchRegisterRequest.md)
- [MatchupDataRequest](docs/MatchupDataRequest.md)
- [MatchupRecord](docs/MatchupRecord.md)
- [PlayerPoolEntry](docs/PlayerPoolEntry.md)
- [PlayerPoolRequest](docs/PlayerPoolRequest.md)
- [PostTossRecalcResponse](docs/PostTossRecalcResponse.md)
- [PreMatchResearchResponse](docs/PreMatchResearchResponse.md)
- [PublicInningsScore](docs/PublicInningsScore.md)
- [PublicScorecardObservation](docs/PublicScorecardObservation.md)
- [RegisteredFixture](docs/RegisteredFixture.md)
- [SaveTeamRequest](docs/SaveTeamRequest.md)
- [ScoreRequest](docs/ScoreRequest.md)
- [TossObservation](docs/TossObservation.md)
- [TossRecordRequest](docs/TossRecordRequest.md)
- [ValidationError](docs/ValidationError.md)
- [XIConfirmRequest](docs/XIConfirmRequest.md)
- [XIObservation](docs/XIObservation.md)

### Authorization

Endpoints do not require authorization.


## About

This TypeScript SDK client supports the [Fetch API](https://fetch.spec.whatwg.org/)
and is automatically generated by the
[OpenAPI Generator](https://openapi-generator.tech) project:

- API version: `0.1.0`
- Package version: `1.0.0`
- Generator version: `7.28.0`
- Build package: `org.openapitools.codegen.languages.TypeScriptFetchClientCodegen`

The generated npm module supports the following:

- Environments
  * Node.js
  * Webpack
  * Browserify
- Language levels
  * ES5 - you must have a Promises/A+ library installed
  * ES6
- Module systems
  * CommonJS
  * ES6 module system


## Development

### Building

To build the TypeScript source code, you need to have Node.js and npm installed.
After cloning the repository, navigate to the project directory and run:

```bash
npm install
npm run build
```

### Publishing

Once you've built the package, you can publish it to npm:

```bash
npm publish
```

## License

[]()
