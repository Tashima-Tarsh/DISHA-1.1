import {parseExtractedReport} from "./extractMatchReport";
import {decodePool} from "./PlayerIntake";
export function verifyExtractedReport(){
 const text=["## **1. Match information**","Parameter","Details","Match","Example A vs Example B","Format","ODI","Venue","Example ground","## **2. Example A — Played last match**","No.","Player","Role","Credits","Selected %","Captain %","1","Test Player One","WK","9","80","20","## **3. Example B — Other players**","Player","Role","Credits","Selected %","Captain %","Test Player Two","BAT","Not visible","0.1","Not visible","## **4. Example A — Historical batting order**","Player","Position 1","Position 2","Position 3","Test Player One","2nd","3rd","—"].join("\n");
 const parsed=parseExtractedReport(text),players=decodePool(parsed.pool);
 if(parsed.fields.format!=="ODI"||players.length!==2||players[0].positions!=="2nd, 3rd"||players[1].credits!==""||players[1].captain!=="")throw Error("Report import regression");
}
