# PortalApi

All URIs are relative to *http://localhost*

| Method | HTTP request | Description |
|------------- | ------------- | -------------|
| [**getBacktestingReplaysApiBacktestingReplaysGet**](PortalApi.md#getbacktestingreplaysapibacktestingreplaysget) | **GET** /api/backtesting/replays | Get Backtesting Replays |
| [**getBoundedNudgesApiPortalBoundedNudgesGet**](PortalApi.md#getboundednudgesapiportalboundednudgesget) | **GET** /api/portal/bounded-nudges | Get Bounded Nudges |
| [**getOwnershipLeverageApiPortalOwnershipLeverageGet**](PortalApi.md#getownershipleverageapiportalownershipleverageget) | **GET** /api/portal/ownership-leverage | Get Ownership Leverage |
| [**getPortalMatchDataApiPortalMatchDataGet**](PortalApi.md#getportalmatchdataapiportalmatchdataget) | **GET** /api/portal/match-data | Get Portal Match Data |
| [**getPortalMatchRosterApiPortalRosterGet**](PortalApi.md#getportalmatchrosterapiportalrosterget) | **GET** /api/portal/roster | Get Portal Match Roster |
| [**getPortalMatchesCatalogApiPortalMatchesGet**](PortalApi.md#getportalmatchescatalogapiportalmatchesget) | **GET** /api/portal/matches | Get Portal Matches Catalog |
| [**indexLegacyGet**](PortalApi.md#indexlegacyget) | **GET** /legacy | Index |
| [**livePortalPortalGet**](PortalApi.md#liveportalportalget) | **GET** /portal | Live Portal |
| [**runDfsContestSimulationApiPortalDfsContestSimGet**](PortalApi.md#rundfscontestsimulationapiportaldfscontestsimget) | **GET** /api/portal/dfs-contest-sim | Run Dfs Contest Simulation |
| [**solvePortalLineupApiPortalSolveLineupGet**](PortalApi.md#solveportallineupapiportalsolvelineupget) | **GET** /api/portal/solve-lineup | Solve Portal Lineup |
| [**solvePortalLineupApiPortalSolveLineupPost**](PortalApi.md#solveportallineupapiportalsolvelineuppost) | **POST** /api/portal/solve-lineup | Solve Portal Lineup |



## getBacktestingReplaysApiBacktestingReplaysGet

> any getBacktestingReplaysApiBacktestingReplaysGet()

Get Backtesting Replays

Runs empirical ball-by-ball backtesting against historical DuckDB fixtures.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { GetBacktestingReplaysApiBacktestingReplaysGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  try {
    const data = await api.getBacktestingReplaysApiBacktestingReplaysGet();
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


## getBoundedNudgesApiPortalBoundedNudgesGet

> any getBoundedNudgesApiPortalBoundedNudgesGet(matchId)

Get Bounded Nudges

No caller-attested tactical nudges or observed calibration ledger is configured.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { GetBoundedNudgesApiPortalBoundedNudgesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetBoundedNudgesApiPortalBoundedNudgesGetRequest;

  try {
    const data = await api.getBoundedNudgesApiPortalBoundedNudgesGet(body);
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


## getOwnershipLeverageApiPortalOwnershipLeverageGet

> any getOwnershipLeverageApiPortalOwnershipLeverageGet(matchId)

Get Ownership Leverage

Calculates public ownership psychology and GPP Leverage for all 22 players.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { GetOwnershipLeverageApiPortalOwnershipLeverageGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  const body = {
    // string (optional)
    matchId: matchId_example,
  } satisfies GetOwnershipLeverageApiPortalOwnershipLeverageGetRequest;

  try {
    const data = await api.getOwnershipLeverageApiPortalOwnershipLeverageGet(body);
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
| **matchId** | `string` |  | [Optional] [Defaults to `&#39;161190&#39;`] |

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


## getPortalMatchDataApiPortalMatchDataGet

> any getPortalMatchDataApiPortalMatchDataGet(matchId)

Get Portal Match Data

Fixture-specific, validated data only; never invent a venue/pitch.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { GetPortalMatchDataApiPortalMatchDataGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  const body = {
    // string
    matchId: matchId_example,
  } satisfies GetPortalMatchDataApiPortalMatchDataGetRequest;

  try {
    const data = await api.getPortalMatchDataApiPortalMatchDataGet(body);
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


## getPortalMatchRosterApiPortalRosterGet

> any getPortalMatchRosterApiPortalRosterGet(matchId)

Get Portal Match Roster

Resolve only the requested/active fixture; unavailable rosters fail closed.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { GetPortalMatchRosterApiPortalRosterGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  const body = {
    // string (optional)
    matchId: matchId_example,
  } satisfies GetPortalMatchRosterApiPortalRosterGetRequest;

  try {
    const data = await api.getPortalMatchRosterApiPortalRosterGet(body);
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


## getPortalMatchesCatalogApiPortalMatchesGet

> any getPortalMatchesCatalogApiPortalMatchesGet()

Get Portal Matches Catalog

Only persisted, user-attested fixtures belong in the active catalog.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { GetPortalMatchesCatalogApiPortalMatchesGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  try {
    const data = await api.getPortalMatchesCatalogApiPortalMatchesGet();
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


## indexLegacyGet

> string indexLegacyGet()

Index

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { IndexLegacyGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  try {
    const data = await api.indexLegacyGet();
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

**string**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `text/html`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## livePortalPortalGet

> string livePortalPortalGet()

Live Portal

Retire the unused legacy HTML UI; the React application is the supported UI.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { LivePortalPortalGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  try {
    const data = await api.livePortalPortalGet();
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

**string**

### Authorization

No authorization required

### HTTP request headers

- **Content-Type**: Not defined
- **Accept**: `text/html`


### HTTP response details
| Status code | Description | Response headers |
|-------------|-------------|------------------|
| **200** | Successful Response |  -  |

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


## runDfsContestSimulationApiPortalDfsContestSimGet

> any runDfsContestSimulationApiPortalDfsContestSimGet(matchId, nSims)

Run Dfs Contest Simulation

Executes full Copula Correlation + Dream11 Contest Simulation across match lineups.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { RunDfsContestSimulationApiPortalDfsContestSimGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  const body = {
    // string
    matchId: matchId_example,
    // number (optional)
    nSims: 56,
  } satisfies RunDfsContestSimulationApiPortalDfsContestSimGetRequest;

  try {
    const data = await api.runDfsContestSimulationApiPortalDfsContestSimGet(body);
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
| **nSims** | `number` |  | [Optional] [Defaults to `2500`] |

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


## solvePortalLineupApiPortalSolveLineupGet

> any solvePortalLineupApiPortalSolveLineupGet(matchId, scenario, targetUnspent, minDiffs)

Solve Portal Lineup

Executes Google OR-Tools CP-SAT MILP to solve a constrained anti-chalk portfolio lineup.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { SolvePortalLineupApiPortalSolveLineupGetRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    scenario: scenario_example,
    // number (optional)
    targetUnspent: 8.14,
    // number (optional)
    minDiffs: 56,
  } satisfies SolvePortalLineupApiPortalSolveLineupGetRequest;

  try {
    const data = await api.solvePortalLineupApiPortalSolveLineupGet(body);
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
| **scenario** | `string` |  | [Optional] [Defaults to `&#39;balanced&#39;`] |
| **targetUnspent** | `number` |  | [Optional] [Defaults to `14.0`] |
| **minDiffs** | `number` |  | [Optional] [Defaults to `2`] |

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


## solvePortalLineupApiPortalSolveLineupPost

> any solvePortalLineupApiPortalSolveLineupPost(matchId, scenario, targetUnspent, minDiffs)

Solve Portal Lineup

Executes Google OR-Tools CP-SAT MILP to solve a constrained anti-chalk portfolio lineup.

### Example

```ts
import {
  Configuration,
  PortalApi,
} from '@disha/api-client';
import type { SolvePortalLineupApiPortalSolveLineupPostRequest } from '@disha/api-client';

async function example() {
  console.log("🚀 Testing @disha/api-client SDK...");
  const api = new PortalApi();

  const body = {
    // string
    matchId: matchId_example,
    // string (optional)
    scenario: scenario_example,
    // number (optional)
    targetUnspent: 8.14,
    // number (optional)
    minDiffs: 56,
  } satisfies SolvePortalLineupApiPortalSolveLineupPostRequest;

  try {
    const data = await api.solvePortalLineupApiPortalSolveLineupPost(body);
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
| **scenario** | `string` |  | [Optional] [Defaults to `&#39;balanced&#39;`] |
| **targetUnspent** | `number` |  | [Optional] [Defaults to `14.0`] |
| **minDiffs** | `number` |  | [Optional] [Defaults to `2`] |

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

