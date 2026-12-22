# StableResearchApiApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**datedMatchupEvidenceApiV1EvidenceMatchupGet**](StableResearchApiApi.md#datedmatchupevidenceapiv1evidencematchupget) | **GET** /api/v1/evidence/matchup | Dated Matchup Evidence |
| [**evaluationApiV1EvaluationGet**](StableResearchApiApi.md#evaluationapiv1evaluationget) | **GET** /api/v1/evaluation | Evaluation |
| [**fixtureRosterApiV1FixturesFixtureIdRosterGet**](StableResearchApiApi.md#fixturerosterapiv1fixturesfixtureidrosterget) | **GET** /api/v1/fixtures/{fixture_id}/roster | Fixture Roster |
| [**freeBrowserPoolApiV1FreeBrowserPoolPost**](StableResearchApiApi.md#freebrowserpoolapiv1freebrowserpoolpost) | **POST** /api/v1/free/browser-pool | Free Browser Pool |
| [**freeGenerateAndStoreApiV1FreeMatchesMatchIdGeneratePost**](StableResearchApiApi.md#freegenerateandstoreapiv1freematchesmatchidgeneratepost) | **POST** /api/v1/free/matches/{match_id}/generate | Free Generate And Store |
| [**freeLatestReportApiV1FreeMatchesMatchIdLatestReportGet**](StableResearchApiApi.md#freelatestreportapiv1freematchesmatchidlatestreportget) | **GET** /api/v1/free/matches/{match_id}/latest-report | Free Latest Report |
| [**freeMatchResearchApiV1FreeMatchesMatchIdGet**](StableResearchApiApi.md#freematchresearchapiv1freematchesmatchidget) | **GET** /api/v1/free/matches/{match_id} | Free Match Research |
| [**freeRecommendationsApiV1FreeMatchesMatchIdRecommendationsGet**](StableResearchApiApi.md#freerecommendationsapiv1freematchesmatchidrecommendationsget) | **GET** /api/v1/free/matches/{match_id}/recommendations | Free Recommendations |
| [**freeRegisterFixtureApiV1FreeFixturesPost**](StableResearchApiApi.md#freeregisterfixtureapiv1freefixturespost) | **POST** /api/v1/free/fixtures | Free Register Fixture |
| [**freeScorecardApiV1FreeScorecardsMatchIdGet**](StableResearchApiApi.md#freescorecardapiv1freescorecardsmatchidget) | **GET** /api/v1/free/scorecards/{match_id} | Free Scorecard |
| [**freeScorecardObservationApiV1FreeScorecardObservationsPost**](StableResearchApiApi.md#freescorecardobservationapiv1freescorecardobservationspost) | **POST** /api/v1/free/scorecard-observations | Free Scorecard Observation |
| [**freeSyncWbblArchiveApiV1FreeWbblSyncPost**](StableResearchApiApi.md#freesyncwbblarchiveapiv1freewbblsyncpost) | **POST** /api/v1/free/wbbl/sync | Free Sync Wbbl Archive |
| [**freeTossObservationApiV1FreeTossObservationsPost**](StableResearchApiApi.md#freetossobservationapiv1freetossobservationspost) | **POST** /api/v1/free/toss-observations | Free Toss Observation |
| [**freeWatchlistApiV1FreeWatchlistGet**](StableResearchApiApi.md#freewatchlistapiv1freewatchlistget) | **GET** /api/v1/free/watchlist | Free Watchlist |
| [**freeWbblHistoryApiV1FreeWbblHistoryPlayerNameGet**](StableResearchApiApi.md#freewbblhistoryapiv1freewbblhistoryplayernameget) | **GET** /api/v1/free/wbbl-history/{player_name} | Free Wbbl History |
| [**freeWbblMatchupApiV1FreeWbblMatchupGet**](StableResearchApiApi.md#freewbblmatchupapiv1freewbblmatchupget) | **GET** /api/v1/free/wbbl-matchup | Free Wbbl Matchup |
| [**freeXiObservationApiV1FreeXiObservationsPost**](StableResearchApiApi.md#freexiobservationapiv1freexiobservationspost) | **POST** /api/v1/free/xi-observations | Free Xi Observation |
| [**listEnginesApiV1EnginesGet**](StableResearchApiApi.md#listenginesapiv1enginesget) | **GET** /api/v1/engines | List Engines |
| [**listFixturesApiV1FixturesGet**](StableResearchApiApi.md#listfixturesapiv1fixturesget) | **GET** /api/v1/fixtures | List Fixtures |
| [**liveProviderReadinessApiV1LiveProvidersGet**](StableResearchApiApi.md#liveproviderreadinessapiv1liveprovidersget) | **GET** /api/v1/live/providers | Live Provider Readiness |
| [**optimizeApiV1OptimizePost**](StableResearchApiApi.md#optimizeapiv1optimizepost) | **POST** /api/v1/optimize | Optimize |
| [**outOfTimeModelEvaluationApiV1EvaluationModelGet**](StableResearchApiApi.md#outoftimemodelevaluationapiv1evaluationmodelget) | **GET** /api/v1/evaluation/model | Out Of Time Model Evaluation |
| [**ownershipEstimationStatusApiV1OwnershipEstimationStatusGet**](StableResearchApiApi.md#ownershipestimationstatusapiv1ownershipestimationstatusget) | **GET** /api/v1/ownership/estimation-status | Ownership Estimation Status |
| [**researchReadinessApiV1ReadinessGet**](StableResearchApiApi.md#researchreadinessapiv1readinessget) | **GET** /api/v1/readiness | Research Readiness |
| [**scoreApiV1ScorePost**](StableResearchApiApi.md#scoreapiv1scorepost) | **POST** /api/v1/score | Score |
| [**scoreObservedEvidenceApiV1ScoreEvidencePost**](StableResearchApiApi.md#scoreobservedevidenceapiv1scoreevidencepost) | **POST** /api/v1/score/evidence | Score Observed Evidence |
| [**scoringRulesApiV1ScoringRulesGet**](StableResearchApiApi.md#scoringrulesapiv1scoringrulesget) | **GET** /api/v1/scoring/rules | Scoring Rules |
| [**verifiedLiveXiApiV1LiveVerifyXiPost**](StableResearchApiApi.md#verifiedlivexiapiv1liveverifyxipost) | **POST** /api/v1/live/verify-xi | Verified Live Xi |



## datedMatchupEvidenceApiV1EvidenceMatchupGet

> any datedMatchupEvidenceApiV1EvidenceMatchupGet(batter, bowler, before, gender, format, competition, authorization)

Dated Matchup Evidence

Bridge to the existing IAM-backed, date-exclusive canonical evidence source.

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { DatedMatchupEvidenceApiV1EvidenceMatchupGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string
    batter: batter_example,
    // string
    bowler: bowler_example,
    // string
    before: before_example,
    // 'male' | 'female'
    gender: gender_example,
    // 'T20' | 'IT20' | 'ODI' | 'ODM' | 'Test' | 'MDM'
    format: format_example,
    // string (optional)
    competition: competition_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies DatedMatchupEvidenceApiV1EvidenceMatchupGetRequest;

  try {
    const data = await api.datedMatchupEvidenceApiV1EvidenceMatchupGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **batter** | `string` |  | [Defaults to `undefined`] |
| **bowler** | `string` |  | [Defaults to `undefined`] |
| **before** | `string` |  | [Defaults to `undefined`] |
| **gender** | `male`, `female` |  | [Defaults to `undefined`] [Enum: male, female] |
| **format** | `T20`, `IT20`, `ODI`, `ODM`, `Test`, `MDM` |  | [Defaults to `undefined`] [Enum: T20, IT20, ODI, ODM, Test, MDM] |
| **competition** | `string` |  | [Optional] [Defaults to `undefined`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## evaluationApiV1EvaluationGet

> any evaluationApiV1EvaluationGet()

Evaluation

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { EvaluationApiV1EvaluationGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  try {
    const data = await api.evaluationApiV1EvaluationGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## fixtureRosterApiV1FixturesFixtureIdRosterGet

> any fixtureRosterApiV1FixturesFixtureIdRosterGet(fixtureId)

Fixture Roster

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FixtureRosterApiV1FixturesFixtureIdRosterGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string
    fixtureId: fixtureId_example,
  } satisfies FixtureRosterApiV1FixturesFixtureIdRosterGetRequest;

  try {
    const data = await api.fixtureRosterApiV1FixturesFixtureIdRosterGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **fixtureId** | `string` |  | [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeBrowserPoolApiV1FreeBrowserPoolPost

> any freeBrowserPoolApiV1FreeBrowserPoolPost(browserPoolSnapshot, authorization)

Free Browser Pool

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeBrowserPoolApiV1FreeBrowserPoolPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // BrowserPoolSnapshot
    browserPoolSnapshot: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeBrowserPoolApiV1FreeBrowserPoolPostRequest;

  try {
    const data = await api.freeBrowserPoolApiV1FreeBrowserPoolPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **browserPoolSnapshot** | [BrowserPoolSnapshot](BrowserPoolSnapshot.md) |  | |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeGenerateAndStoreApiV1FreeMatchesMatchIdGeneratePost

> any freeGenerateAndStoreApiV1FreeMatchesMatchIdGeneratePost(matchId, teams, maxOverlap, authorization)

Free Generate And Store

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeGenerateAndStoreApiV1FreeMatchesMatchIdGeneratePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string
    matchId: matchId_example,
    // number (optional)
    teams: 56,
    // number (optional)
    maxOverlap: 56,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeGenerateAndStoreApiV1FreeMatchesMatchIdGeneratePostRequest;

  try {
    const data = await api.freeGenerateAndStoreApiV1FreeMatchesMatchIdGeneratePost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |
| **teams** | `number` |  | [Optional] [Defaults to `3`] |
| **maxOverlap** | `number` |  | [Optional] [Defaults to `8`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeLatestReportApiV1FreeMatchesMatchIdLatestReportGet

> any freeLatestReportApiV1FreeMatchesMatchIdLatestReportGet(matchId, authorization)

Free Latest Report

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeLatestReportApiV1FreeMatchesMatchIdLatestReportGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeLatestReportApiV1FreeMatchesMatchIdLatestReportGetRequest;

  try {
    const data = await api.freeLatestReportApiV1FreeMatchesMatchIdLatestReportGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeMatchResearchApiV1FreeMatchesMatchIdGet

> any freeMatchResearchApiV1FreeMatchesMatchIdGet(matchId, authorization)

Free Match Research

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeMatchResearchApiV1FreeMatchesMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeMatchResearchApiV1FreeMatchesMatchIdGetRequest;

  try {
    const data = await api.freeMatchResearchApiV1FreeMatchesMatchIdGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeRecommendationsApiV1FreeMatchesMatchIdRecommendationsGet

> any freeRecommendationsApiV1FreeMatchesMatchIdRecommendationsGet(matchId, teams, maxOverlap, authorization)

Free Recommendations

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeRecommendationsApiV1FreeMatchesMatchIdRecommendationsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string
    matchId: matchId_example,
    // number (optional)
    teams: 56,
    // number (optional)
    maxOverlap: 56,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeRecommendationsApiV1FreeMatchesMatchIdRecommendationsGetRequest;

  try {
    const data = await api.freeRecommendationsApiV1FreeMatchesMatchIdRecommendationsGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |
| **teams** | `number` |  | [Optional] [Defaults to `3`] |
| **maxOverlap** | `number` |  | [Optional] [Defaults to `8`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeRegisterFixtureApiV1FreeFixturesPost

> any freeRegisterFixtureApiV1FreeFixturesPost(registeredFixture, authorization)

Free Register Fixture

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeRegisterFixtureApiV1FreeFixturesPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // RegisteredFixture
    registeredFixture: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeRegisterFixtureApiV1FreeFixturesPostRequest;

  try {
    const data = await api.freeRegisterFixtureApiV1FreeFixturesPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **registeredFixture** | [RegisteredFixture](RegisteredFixture.md) |  | |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeScorecardApiV1FreeScorecardsMatchIdGet

> any freeScorecardApiV1FreeScorecardsMatchIdGet(matchId, authorization)

Free Scorecard

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeScorecardApiV1FreeScorecardsMatchIdGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeScorecardApiV1FreeScorecardsMatchIdGetRequest;

  try {
    const data = await api.freeScorecardApiV1FreeScorecardsMatchIdGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **matchId** | `string` |  | [Defaults to `undefined`] |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeScorecardObservationApiV1FreeScorecardObservationsPost

> any freeScorecardObservationApiV1FreeScorecardObservationsPost(publicScorecardObservation, authorization)

Free Scorecard Observation

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeScorecardObservationApiV1FreeScorecardObservationsPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // PublicScorecardObservation
    publicScorecardObservation: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeScorecardObservationApiV1FreeScorecardObservationsPostRequest;

  try {
    const data = await api.freeScorecardObservationApiV1FreeScorecardObservationsPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **publicScorecardObservation** | [PublicScorecardObservation](PublicScorecardObservation.md) |  | |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeSyncWbblArchiveApiV1FreeWbblSyncPost

> any freeSyncWbblArchiveApiV1FreeWbblSyncPost(authorization)

Free Sync Wbbl Archive

Download open, attributed historical WBBL data; never live match facts.

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeSyncWbblArchiveApiV1FreeWbblSyncPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeSyncWbblArchiveApiV1FreeWbblSyncPostRequest;

  try {
    const data = await api.freeSyncWbblArchiveApiV1FreeWbblSyncPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeTossObservationApiV1FreeTossObservationsPost

> any freeTossObservationApiV1FreeTossObservationsPost(tossObservation, authorization)

Free Toss Observation

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeTossObservationApiV1FreeTossObservationsPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // TossObservation
    tossObservation: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeTossObservationApiV1FreeTossObservationsPostRequest;

  try {
    const data = await api.freeTossObservationApiV1FreeTossObservationsPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **tossObservation** | [TossObservation](TossObservation.md) |  | |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeWatchlistApiV1FreeWatchlistGet

> any freeWatchlistApiV1FreeWatchlistGet(authorization)

Free Watchlist

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeWatchlistApiV1FreeWatchlistGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeWatchlistApiV1FreeWatchlistGetRequest;

  try {
    const data = await api.freeWatchlistApiV1FreeWatchlistGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeWbblHistoryApiV1FreeWbblHistoryPlayerNameGet

> any freeWbblHistoryApiV1FreeWbblHistoryPlayerNameGet(playerName, before)

Free Wbbl History

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeWbblHistoryApiV1FreeWbblHistoryPlayerNameGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string
    playerName: playerName_example,
    // Date
    before: 2013-10-20,
  } satisfies FreeWbblHistoryApiV1FreeWbblHistoryPlayerNameGetRequest;

  try {
    const data = await api.freeWbblHistoryApiV1FreeWbblHistoryPlayerNameGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **playerName** | `string` |  | [Defaults to `undefined`] |
| **before** | `Date` |  | [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeWbblMatchupApiV1FreeWbblMatchupGet

> any freeWbblMatchupApiV1FreeWbblMatchupGet(batter, bowler, before)

Free Wbbl Matchup

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeWbblMatchupApiV1FreeWbblMatchupGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // string
    batter: batter_example,
    // string
    bowler: bowler_example,
    // Date
    before: 2013-10-20,
  } satisfies FreeWbblMatchupApiV1FreeWbblMatchupGetRequest;

  try {
    const data = await api.freeWbblMatchupApiV1FreeWbblMatchupGet(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **batter** | `string` |  | [Defaults to `undefined`] |
| **bowler** | `string` |  | [Defaults to `undefined`] |
| **before** | `Date` |  | [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## freeXiObservationApiV1FreeXiObservationsPost

> any freeXiObservationApiV1FreeXiObservationsPost(xIObservation, authorization)

Free Xi Observation

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { FreeXiObservationApiV1FreeXiObservationsPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // XIObservation
    xIObservation: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies FreeXiObservationApiV1FreeXiObservationsPostRequest;

  try {
    const data = await api.freeXiObservationApiV1FreeXiObservationsPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **xIObservation** | [XIObservation](XIObservation.md) |  | |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## listEnginesApiV1EnginesGet

> any listEnginesApiV1EnginesGet()

List Engines

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { ListEnginesApiV1EnginesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  try {
    const data = await api.listEnginesApiV1EnginesGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## listFixturesApiV1FixturesGet

> any listFixturesApiV1FixturesGet()

List Fixtures

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { ListFixturesApiV1FixturesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  try {
    const data = await api.listFixturesApiV1FixturesGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## liveProviderReadinessApiV1LiveProvidersGet

> any liveProviderReadinessApiV1LiveProvidersGet()

Live Provider Readiness

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { LiveProviderReadinessApiV1LiveProvidersGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  try {
    const data = await api.liveProviderReadinessApiV1LiveProvidersGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## optimizeApiV1OptimizePost

> any optimizeApiV1OptimizePost(glEngineApiV1OptimizeRequest)

Optimize

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { OptimizeApiV1OptimizePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // GlEngineApiV1OptimizeRequest
    glEngineApiV1OptimizeRequest: ...,
  } satisfies OptimizeApiV1OptimizePostRequest;

  try {
    const data = await api.optimizeApiV1OptimizePost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **glEngineApiV1OptimizeRequest** | [GlEngineApiV1OptimizeRequest](GlEngineApiV1OptimizeRequest.md) |  | |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## outOfTimeModelEvaluationApiV1EvaluationModelGet

> any outOfTimeModelEvaluationApiV1EvaluationModelGet()

Out Of Time Model Evaluation

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { OutOfTimeModelEvaluationApiV1EvaluationModelGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  try {
    const data = await api.outOfTimeModelEvaluationApiV1EvaluationModelGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## ownershipEstimationStatusApiV1OwnershipEstimationStatusGet

> any ownershipEstimationStatusApiV1OwnershipEstimationStatusGet()

Ownership Estimation Status

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { OwnershipEstimationStatusApiV1OwnershipEstimationStatusGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  try {
    const data = await api.ownershipEstimationStatusApiV1OwnershipEstimationStatusGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## researchReadinessApiV1ReadinessGet

> any researchReadinessApiV1ReadinessGet()

Research Readiness

Measured local readiness, never an assertion of provider-verified XI or ROI.

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { ResearchReadinessApiV1ReadinessGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  try {
    const data = await api.researchReadinessApiV1ReadinessGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## scoreApiV1ScorePost

> any scoreApiV1ScorePost(scoreRequest)

Score

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { ScoreApiV1ScorePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // ScoreRequest
    scoreRequest: ...,
  } satisfies ScoreApiV1ScorePostRequest;

  try {
    const data = await api.scoreApiV1ScorePost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **scoreRequest** | [ScoreRequest](ScoreRequest.md) |  | |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## scoreObservedEvidenceApiV1ScoreEvidencePost

> any scoreObservedEvidenceApiV1ScoreEvidencePost(evidenceScoreRequest)

Score Observed Evidence

One strict current-profile scoring implementation, shared with AWS.

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { ScoreObservedEvidenceApiV1ScoreEvidencePostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // EvidenceScoreRequest
    evidenceScoreRequest: ...,
  } satisfies ScoreObservedEvidenceApiV1ScoreEvidencePostRequest;

  try {
    const data = await api.scoreObservedEvidenceApiV1ScoreEvidencePost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **evidenceScoreRequest** | [EvidenceScoreRequest](EvidenceScoreRequest.md) |  | |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## scoringRulesApiV1ScoringRulesGet

> any scoringRulesApiV1ScoringRulesGet()

Scoring Rules

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { ScoringRulesApiV1ScoringRulesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  try {
    const data = await api.scoringRulesApiV1ScoringRulesGet();
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters

This endpoint does not need any parameter.

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## verifiedLiveXiApiV1LiveVerifyXiPost

> any verifiedLiveXiApiV1LiveVerifyXiPost(liveXIRequest, authorization)

Verified Live Xi

### Example

```ts
import {
  Configuration,
  StableResearchApiApi,
} from '@disha/api-client';
import type { VerifiedLiveXiApiV1LiveVerifyXiPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new StableResearchApiApi();

  const body = {
    // LiveXIRequest
    liveXIRequest: ...,
    // string (optional)
    authorization: authorization_example,
  } satisfies VerifiedLiveXiApiV1LiveVerifyXiPostRequest;

  try {
    const data = await api.verifiedLiveXiApiV1LiveVerifyXiPost(body);
    console.log(data);
  } catch (error) {
    console.error(error);
  }
}

// Run the test
example().catch(console.error);
```

### Parameters


| Name | Type | Description  | Notes |
|------------- | ------------- | ------------- | -------------|
| **liveXIRequest** | [LiveXIRequest](LiveXIRequest.md) |  | |
| **authorization** | `string` |  | [Optional] [Defaults to `undefined`] |

### Return type

**any**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: `application/json`
- **Accept**: `application/json`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |
| **422** | Validation Error |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)

