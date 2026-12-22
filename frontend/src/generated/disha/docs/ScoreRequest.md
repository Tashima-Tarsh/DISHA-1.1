
# ScoreRequest


## Properties

Name | Type
------------ | -------------
`ruleVersion` | string
`role` | string
`wasDismissed` | boolean
`matchFormat` | string
`runs` | number
`fours` | number
`sixes` | number
`ballsFaced` | number
`wickets` | number
`bowledLbw` | number
`oversBowled` | number
`runsConceded` | number
`maidens` | number
`dots` | number
`catches` | number
`stumpings` | number
`runOutsDirect` | number
`runOutsIndirect` | number
`isPlaying` | boolean
`isWomens` | boolean
`isCaptain` | boolean
`isViceCaptain` | boolean

## Example

```typescript
import type { ScoreRequest } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "ruleVersion": null,
  "role": null,
  "wasDismissed": null,
  "matchFormat": null,
  "runs": null,
  "fours": null,
  "sixes": null,
  "ballsFaced": null,
  "wickets": null,
  "bowledLbw": null,
  "oversBowled": null,
  "runsConceded": null,
  "maidens": null,
  "dots": null,
  "catches": null,
  "stumpings": null,
  "runOutsDirect": null,
  "runOutsIndirect": null,
  "isPlaying": null,
  "isWomens": null,
  "isCaptain": null,
  "isViceCaptain": null,
} satisfies ScoreRequest

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as ScoreRequest
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


