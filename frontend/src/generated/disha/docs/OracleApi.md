# OracleApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**getDlsTargetApiMatchupsDlsGet**](OracleApi.md#getdlstargetapimatchupsdlsget) | **GET** /api/matchups/dls | Get Dls Target |
| [**getMatchupH2hApiMatchupsH2hGet**](OracleApi.md#getmatchuph2hapimatchupsh2hget) | **GET** /api/matchups/h2h | Get Matchup H2H |
| [**getOraclePlayerPropsApiOraclePlayerPropsGet**](OracleApi.md#getoracleplayerpropsapioracleplayerpropsget) | **GET** /api/oracle/player-props | Get Oracle Player Props |
| [**getOracleTeamPhaseApiOracleTeamPhaseTeamNameGet**](OracleApi.md#getoracleteamphaseapioracleteamphaseteamnameget) | **GET** /api/oracle/team-phase/{team_name} | Get Oracle Team Phase |
| [**getOracleTeamsApiOracleTeamsGet**](OracleApi.md#getoracleteamsapioracleteamsget) | **GET** /api/oracle/teams | Get Oracle Teams |
| [**getOracleValueBetsApiOracleValueBetsGet**](OracleApi.md#getoraclevaluebetsapioraclevaluebetsget) | **GET** /api/oracle/value-bets | Get Oracle Value Bets |
| [**getPitchBoundariesApiPitchBoundaryGeometryGet**](OracleApi.md#getpitchboundariesapipitchboundarygeometryget) | **GET** /api/pitch/boundary-geometry | Get Pitch Boundaries |
| [**getPitchDegradationApiPitchDegradationGet**](OracleApi.md#getpitchdegradationapipitchdegradationget) | **GET** /api/pitch/degradation | Get Pitch Degradation |
| [**getPitchHawkeyeApiPitchHawkeyeGet**](OracleApi.md#getpitchhawkeyeapipitchhawkeyeget) | **GET** /api/pitch/hawkeye | Get Pitch Hawkeye |
| [**getProjectedScoreApiOracleProjectedScoreGet**](OracleApi.md#getprojectedscoreapioracleprojectedscoreget) | **GET** /api/oracle/projected-score | Get Projected Score |
| [**getWinProbabilityApiOracleWinProbabilityGet**](OracleApi.md#getwinprobabilityapioraclewinprobabilityget) | **GET** /api/oracle/win-probability | Get Win Probability |



## getDlsTargetApiMatchupsDlsGet

> any getDlsTargetApiMatchupsDlsGet(firstRuns, firstOvers, secondOvers, wicketsLost)

Get Dls Target

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetDlsTargetApiMatchupsDlsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  const body = {
    // number (optional)
    firstRuns: 56,
    // number (optional)
    firstOvers: 56,
    // number (optional)
    secondOvers: 56,
    // number (optional)
    wicketsLost: 56,
  } satisfies GetDlsTargetApiMatchupsDlsGetRequest;

  try {
    const data = await api.getDlsTargetApiMatchupsDlsGet(body);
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
| **firstRuns** | `number` |  | [Optional] [Defaults to `180`] |
| **firstOvers** | `number` |  | [Optional] [Defaults to `20`] |
| **secondOvers** | `number` |  | [Optional] [Defaults to `15`] |
| **wicketsLost** | `number` |  | [Optional] [Defaults to `0`] |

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


## getMatchupH2hApiMatchupsH2hGet

> any getMatchupH2hApiMatchupsH2hGet(batter, bowler)

Get Matchup H2H

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetMatchupH2hApiMatchupsH2hGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  const body = {
    // string
    batter: batter_example,
    // string
    bowler: bowler_example,
  } satisfies GetMatchupH2hApiMatchupsH2hGetRequest;

  try {
    const data = await api.getMatchupH2hApiMatchupsH2hGet(body);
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


## getOraclePlayerPropsApiOraclePlayerPropsGet

> any getOraclePlayerPropsApiOraclePlayerPropsGet(matchId)

Get Oracle Player Props

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetOraclePlayerPropsApiOraclePlayerPropsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  const body = {
    // string (optional)
    matchId: matchId_example,
  } satisfies GetOraclePlayerPropsApiOraclePlayerPropsGetRequest;

  try {
    const data = await api.getOraclePlayerPropsApiOraclePlayerPropsGet(body);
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
| **matchId** | `string` |  | [Optional] [Defaults to `undefined`] |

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


## getOracleTeamPhaseApiOracleTeamPhaseTeamNameGet

> any getOracleTeamPhaseApiOracleTeamPhaseTeamNameGet(teamName)

Get Oracle Team Phase

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetOracleTeamPhaseApiOracleTeamPhaseTeamNameGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  const body = {
    // string
    teamName: teamName_example,
  } satisfies GetOracleTeamPhaseApiOracleTeamPhaseTeamNameGetRequest;

  try {
    const data = await api.getOracleTeamPhaseApiOracleTeamPhaseTeamNameGet(body);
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
| **teamName** | `string` |  | [Defaults to `undefined`] |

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


## getOracleTeamsApiOracleTeamsGet

> any getOracleTeamsApiOracleTeamsGet()

Get Oracle Teams

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetOracleTeamsApiOracleTeamsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  try {
    const data = await api.getOracleTeamsApiOracleTeamsGet();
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


## getOracleValueBetsApiOracleValueBetsGet

> any getOracleValueBetsApiOracleValueBetsGet(matchId)

Get Oracle Value Bets

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetOracleValueBetsApiOracleValueBetsGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  const body = {
    // string (optional)
    matchId: matchId_example,
  } satisfies GetOracleValueBetsApiOracleValueBetsGetRequest;

  try {
    const data = await api.getOracleValueBetsApiOracleValueBetsGet(body);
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
| **matchId** | `string` |  | [Optional] [Defaults to `undefined`] |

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


## getPitchBoundariesApiPitchBoundaryGeometryGet

> any getPitchBoundariesApiPitchBoundaryGeometryGet()

Get Pitch Boundaries

Boundary distances and hit probabilities require sourced venue measurements.

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetPitchBoundariesApiPitchBoundaryGeometryGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  try {
    const data = await api.getPitchBoundariesApiPitchBoundaryGeometryGet();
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


## getPitchDegradationApiPitchDegradationGet

> any getPitchDegradationApiPitchDegradationGet(over, innings)

Get Pitch Degradation

Do not market heuristic pitch wear and dew values as observations.

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetPitchDegradationApiPitchDegradationGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  const body = {
    // number (optional)
    over: 8.14,
    // number (optional)
    innings: 56,
  } satisfies GetPitchDegradationApiPitchDegradationGetRequest;

  try {
    const data = await api.getPitchDegradationApiPitchDegradationGet(body);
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
| **over** | `number` |  | [Optional] [Defaults to `10.0`] |
| **innings** | `number` |  | [Optional] [Defaults to `2`] |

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


## getPitchHawkeyeApiPitchHawkeyeGet

> any getPitchHawkeyeApiPitchHawkeyeGet(bowlerType)

Get Pitch Hawkeye

No observed tracking feed is configured; never export model assumptions as Hawk-Eye.

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetPitchHawkeyeApiPitchHawkeyeGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  const body = {
    // string (optional)
    bowlerType: bowlerType_example,
  } satisfies GetPitchHawkeyeApiPitchHawkeyeGetRequest;

  try {
    const data = await api.getPitchHawkeyeApiPitchHawkeyeGet(body);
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
| **bowlerType** | `string` |  | [Optional] [Defaults to `&#39;Pace&#39;`] |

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


## getProjectedScoreApiOracleProjectedScoreGet

> any getProjectedScoreApiOracleProjectedScoreGet(currentRuns, overs, wicketsLost)

Get Projected Score

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetProjectedScoreApiOracleProjectedScoreGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  const body = {
    // number
    currentRuns: 56,
    // number
    overs: 8.14,
    // number
    wicketsLost: 56,
  } satisfies GetProjectedScoreApiOracleProjectedScoreGetRequest;

  try {
    const data = await api.getProjectedScoreApiOracleProjectedScoreGet(body);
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
| **currentRuns** | `number` |  | [Defaults to `undefined`] |
| **overs** | `number` |  | [Defaults to `undefined`] |
| **wicketsLost** | `number` |  | [Defaults to `undefined`] |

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


## getWinProbabilityApiOracleWinProbabilityGet

> any getWinProbabilityApiOracleWinProbabilityGet(target, current, ballsLeft, wicketsLeft)

Get Win Probability

### Example

```ts
import {
  Configuration,
  OracleApi,
} from '@disha/api-client';
import type { GetWinProbabilityApiOracleWinProbabilityGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new OracleApi();

  const body = {
    // number
    target: 56,
    // number
    current: 56,
    // number
    ballsLeft: 56,
    // number
    wicketsLeft: 56,
  } satisfies GetWinProbabilityApiOracleWinProbabilityGetRequest;

  try {
    const data = await api.getWinProbabilityApiOracleWinProbabilityGet(body);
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
| **target** | `number` |  | [Defaults to `undefined`] |
| **current** | `number` |  | [Defaults to `undefined`] |
| **ballsLeft** | `number` |  | [Defaults to `undefined`] |
| **wicketsLeft** | `number` |  | [Defaults to `undefined`] |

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

